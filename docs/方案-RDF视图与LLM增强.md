# 方案：OxigraphStore RDF/SPARQL 视图 + LLM 建图增强

> 对应 `docs/解决方案.md` §7「后续演进」条目落地（2026-09-07，MVP 阶段）。
> 状态：核心能力 + 五面接口 + SPARQL 护栏（白名单/超时/分页）+ 单测已落地
> （`pytest tests` 41 passed）；`pyoxigraph` 依赖已在 requirements/pyproject
> 经 `semantica[tripletstore-oxigraph]` 声明；真实 LLM provider 出网验收、
> 镜像构建复验列为待人工/后续项。

## 1. 目标

在现有 SQLite 稳定 ID 记录之上提供两个**可选增强**，均不影响无 semantica/无
外网的核心功能（守卫式导入 + 确定降级，与 `adapters/retrieval.py` 同风格）：

1. **RDF/SPARQL 视图**：以 `semantica.triplet_store.oxigraph_store.OxigraphStore`
   为后端，把当前图的活动记录（EntityRecord/RelationRecord）实时映射为 RDF 三元组，
   提供 SPARQL 查询与 RDF 序列化导出（只读补强，SQLite 仍是事实源）。
2. **LLM 建图增强**：文本建图候选实体（规则抽取）可选地经 semantica
   `semantic_extract.LLMExtraction`（实际类名，支持 openai/gemini/groq/anthropic/
   ollama/huggingface_llm）做实体级增强（去噪/纠名/置信度）；未绑定 graphSchema 时
   开放抽取实体类型与原文谓词，默认关闭。

## 2. RDF 词汇表（稳定 ID → 稳定 IRI）

- 实体 IRI：`urn:ge:entity:{graph_id}:{entity_id}`（分段经 IRI 百分号编码）
- 关系 IRI：`urn:ge:relation:{graph_id}:{relation_id}`
- 谓词命名空间：`urn:ge:kg#`
  - `type` 用 `rdf:type`；实体类型 `kg:Entity` / 关系类型 `kg:Relation`；
    名称 `rdfs:label`（外加 `kg:name` / `kg:entityType` / `kg:relationType`）；
  - 语义字段：`kg:docId`、`kg:confidence`（xsd:double）、`kg:alias`、
    `kg:source` / `kg:target`（指向实体 IRI）、`kg:property/{key}`、
    `kg:evidence`（JSON 字面量）；
- 属性值类型映射：bool/int/float → xsd 类型字面量，其余（dict/list）→ JSON 字符串字面量。

IRI 由稳定 ID 派生、跨重建稳定，与 `docs/解决方案.md` 稳定 ID 语义一致。

## 3. 五面接口

- **HTTP**：`GET /api/v1/graph/graphs/{id}/export?format=turtle|nt|nq|rdfxml`
  （原有 jsonl/json 不变）；`POST /api/v1/graph/graphs/{id}/sparql`
  body `{"query": "...", "limit": 0}`（SELECT/ASK/CONSTRUCT/DESCRIBE）。
- **gRPC**：`Sparql` RPC（Envelope，`proto/graph/v1/graph.proto` 已同步）；
  `ExportGraph` 的 `format` 支持上述 RDF 格式。
- **MCP**：工具 `graph_export`（format 扩展）+ 新增 `graph_sparql`。
- **CLI**：`graph-engine export --format turtle` + `graph-engine sparql <graph_id> --query "..."`。
- **Celery**：`export` job 的 `format` 直通 RDF 格式；SPARQL 属同步查询不投 broker。

错误语义：RDF/SPARQL 依赖缺失、SPARQL 空查询/语法错误均收敛为 `200001`（field
`format`/`query`）；图不存在仍 `200404`。

SPARQL 护栏（只读安全，2026-09-08 增补）：
- **白名单**：仅允许 `SELECT/ASK/CONSTRUCT/DESCRIBE` 只读查询表单；写类表单
  （`INSERT/DELETE/LOAD/CLEAR/...`）一律拒绝为 `200001`（field `query`）；
  识别时跳过注释与 `BASE/PREFIX` 声明，字符串字面量内的关键字不干扰判定。
- **超时**：查询执行期按行做墙钟检查（默认 `10s`，`GRAPH_ENGINE_SPARQL_TIMEOUT`
  可调，`0` 关闭），超时即时中止并收敛 `200001`；实时视图构建的一次性映射
  不设中断点，构建完成后下一行检查即生效。
- **分页**：结果行/三元组按 `min(limit, GRAPH_ENGINE_SPARQL_MAX_ROWS)`（默认
  上限 `5000`）流式截断，`limit<=0` 走默认上限；响应附 `rowLimit`/`truncated`
  供调用方感知（ASK 布尔结果无行数概念，不附加）。

## 4. LLM 增强配置与降级

- 入口：五面 build 接口透传 `llm`（HTTP `payload.llm`、gRPC/MCP `llm`、CLI `--llm`、
  Celery `build_text` job `payload.llm`）；缺省读环境变量 `GRAPH_ENGINE_LLM_ENHANCE`
  （默认关闭）。
- provider：`GRAPH_ENGINE_LLM_PROVIDER`（如 `openai`），可选
  `GRAPH_ENGINE_LLM_MODEL` / `GRAPH_ENGINE_LLM_API_KEY`（缺省走 provider 原生
  环境变量如 `OPENAI_API_KEY`）。
- 严格 schema：声明了 `entityTypes` / `relationTypes` 时行为不变——实体类型、关系类型
  与端点方向仍按白名单校验，越界结果丢弃；仅对能在原文定位 span 的候选做增强。
- 开放 schema（P0，2026-11-14）：未声明实体类型时不再跳过 LLM，而是允许模型给出
  非空 `type`（缺省 `concept`）；未声明关系类型时允许模型从原文归纳谓词，写入
  `type` 与 `properties.predicate`。
- 证据门禁：开放 schema 下实体 `evidence` 必须在原文中且包含实体名/别名；关系
  `evidence` 必须在原文中且同时包含两端名称。无有效证据的模型结果直接丢弃。
- 弱边：同句共现、段落兜底与 semantica 共现统一写入 `properties.weak=true`，置信度
  乘以 `0.45`；有证据的 LLM 语义边写入 `weak=false` 并覆盖同端点对的弱边。开放
  schema 的 LLM 关系置信度另乘 `0.95` 证据因子。
- 合并：结果按原候选合并（保留 docId 等字段，采用 LLM 返回的名称/类型/证据/置信度）；
  LLM 新实体必须通过原文证据门禁，标题等未回证候选不会被凭空保留。
- 实体归一（P1，2026-11-14）：同文档内按规范名 + 显式别名做确定性并查集合并，不做
  模糊匹配或向量聚类；类型冲突优先具体类型，其次置信度，别名/证据/属性取并集。响应附
  `resolution.merged` / `resolution.typeConflicts`。
- 跨构建身份复用：新记录命中既有实体的规范名或别名时复用原 `entityId`，类型变更更新
  原节点而不是按 `graphId:type:name` 再派生孪生节点；关系端点同步重映射，新增
  `resolution.reused` / `resolution.typeChanges`。
- 软 schema（P2，2026-11-14）：`POST /ontology/candidates` 在原 `classes` / `relations`
  之外追加 `softSchema`，复用 O-23 的确定性聚合生成可直接审阅的 `graphSchema`，并附
  `kind=soft_schema` / `status=candidate` / `requiresReview=true` / `publishable` /
  `blockers` / `warnings` / `stats`。发布建议的最低支持数为 2；低支持类型、低支持关系、
  未解析端点与候选截断为阻断项，弱边占比过半与无关系候选为告警。该结果**只读**：
  不写图谱 `meta.schema`、不发布本体、不改变抽取；正式 draft/active/retired 与绑定仍由
  core 在人工审核后执行。
- 跨文档一致性（P3，2026-11-14）：新增 `graph_engine/domain/graph_quality.py`，按规范名 /
  显式别名汇总同一图谱内的身份键与证据文档，统计多文档实体/关系、无来源记录，并报告
  `duplicate_identity`（不同实体共享身份键）与 `dangling_relation_endpoint`（关系端点缺实体）。
  审计结果同时挂到 `softSchema.consistency`；重复身份进入软 schema 阻断项，不自动合并。
- gold set 评估（P3，2026-11-14）：`evaluate_gold_set()` 以规范名/别名一对一匹配实体，按
  端点身份 + 关系类型匹配边，输出实体/关系的 precision / recall / F1、类型准确率、缺失与
  多余项；`GraphEngineService.evaluate_graph_quality()` 读取当前图与可选 gold set。
  示例 gold 见 `tests/fixtures/open_schema_gold.json`，作为回归基线；评估只读，不写库、
  不自动修复。
- 降级（不抛错、不触发网络）：provider 未配置 / semantica 不可导入 /
  provider 初始化失败或无凭据 → 返回原候选 + `meta.llm` 说明。

## 5. 依赖与可用性

- RDF/SPARQL 需要 `pyoxigraph`（本开发 venv 已具备；部署安装方式：
  `pip install "semantica[tripletstore-oxigraph]"`）；该依赖已写入
  `requirements.txt`/`pyproject.toml`（`semantica[tripletstore-oxigraph]==0.6.5`），
  Docker 构建会自动拉入，镜像内复验列为待执行项。
- LLM provider 包（openai/google-genai/anthropic/groq/ollama/transformers）本 venv
  已具备；镜像 core-only 变体不含 semantica 时两能力自动降级，不阻塞核心服务。
- 守卫探测结果进程内缓存；导入失败只记 warning。

## 6. 测试

- `tests/test_rdf_llm.py`：RDF 导出格式/缺失图、SPARQL SELECT/ASK/CONSTRUCT/
  limit/错误码/护栏（白名单、分页截断、超时）、LLM 门控与合并语义、无 schema
  开放实体抽取与实体证据门禁，以及 HTTP/gRPC/MCP/CLI 四面对 `sparql` 的接线。
- `tests/test_relations.py`：开放谓词关系、关系证据门禁、弱边降权与严格 schema 回归。
- `tests/test_entity_resolution.py`：别名聚类、具体类型优先、跨构建类型变更复用 ID、
  别名身份复用及关系端点重映射、别名关系证据。
- `tests/test_ontology.py`：软 schema 候选只读性、低支持 / 未解析端点阻断、弱边占比告警，
  以及既有候选聚合 / 截断 / 体检 / 快照回归。
- `tests/test_graph_quality.py`：跨文档共享证据、重复身份与悬空端点审计，以及 gold set
  实体/关系 P/R/F1、类型准确率、缺失/多余项回归。
- 回归：`.venv/bin/python -m pytest tests -q`（P0+P1 相关 47 项已通过；4 个既有 HTTP/gRPC/
  MCP/CLI 集成项在本机沙箱的 TestClient/传输启动处挂起，另行复验）。

## 7. 待人工/后续项

- 出网真实 LLM 增强验证（需要 provider API key）。
- 镜像构建复验（`pyoxigraph` 依赖声明已落地，待 `build_docker.sh` + 冒烟确认）。
- 持久化 RDF 视图（增量索引）暂不做。
- gold set 当前是服务层 / 测试基线，尚未新增 HTTP 合约；如需运营化，再按 SDK 模型评审接线。

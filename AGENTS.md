# Repository Guidelines

Semantica Graph Engine：把已安装的 `semantica`（0.6.5）封装为对外完整服务的图引擎，统一提供
**HTTP / gRPC / Celery / MCP / CLI** 五类接口，并内置 **Semantica Knowledge Explorer Portal**；
open-ikc 的图谱服务能力可消费本引擎。
权威设计文档：`docs/解决方案.md`；gRPC 契约：`proto/graph/v1/graph.proto`；
部署：`docs/本地Docker部署手册.md`（本地构建/启动/离线迁移/运维），速查版 `docs/Docker部署与HAProxy.md`。

## 全系列文件访问硬约束（ikc-*）

- 文件体只认 PyUploadX `fileId`；正文读取一律 `client.download(file_id, dest)`。
- 新链路禁止生成或透传预签名 URL、MinIO/S3 地址、`bucket/object_key`。
- Markdown / 图资产统一 `ikc-asset://<fileId>`；任务载荷只传 `file_id` / `fileId`。
- 权威口径：`/home/sharkyai/ikc-demo/docs/文件访问与下载统一契约.md`。

## Project Structure & Module Organization

- `docs/解决方案.md` — 设计方案（五面接口、分层、稳定 ID/合并/证据/置信度语义）。
- `proto/graph/v1/graph.proto` — gRPC 权威契约；`graph_engine/interfaces/grpc_server.py` 为运行时动态 descriptor 实现。
- `graph_engine/interfaces/` — HTTP / gRPC / Celery / MCP / CLI 五面 + Explorer 门户（`portal_app.py`，
  复用 `semantica[explorer]`）；共用 `application.GraphEngineService`。Celery 任务名 / 队列 / 载荷
  来自 `ikc_sdk.core.queues` 与 `ikc_sdk.core.models.graph_task`，缺省队列 `graph_engine`。
- `graph_engine/domain/` — 引擎内部记录与共享规则适配：稳定 ID、schema 校验、合并规则和抽取约束的
  纯逻辑来自 `ikc_sdk.core.{graph_ids,graph_schema,graph_merge,graph_constraints}`；本层只做兼容包装。
  `constraints.py` 负责 **抽取约束画像**（P4：人工修正沉淀 —— 别名表 / 类型表 / 黑名单 /
  few-shot 样例）的引擎侧持久化接线；画像解析与收敛规则由 SDK 提供，按图持久化在
  `graph_constraints`（SQLite 表 / Neo4j `:GraphEngineGraphConstraint`），经 `GET|PUT /graphs/{id}/constraints`
  与构建载荷 `constraints` 读写；`build_from_text` 在派生稳定 ID 之前应用（改名会改 ID，是期望语义），
  `build_from_records` 只做黑名单 + 关系端点级联。
- `graph_engine/domain/models.py` — 图谱资产的**引擎内部记录类型**；线缆形状（camelCase）经
  `ikc-sdk-lib` 图谱模型校验后序列化，字段清单不在本仓维护（见 §依赖契约（`ikc-sdk-lib`））。
- `graph_engine/persistence/` — 存储实现：`neo4j_store.py`（缺省后端，Neo4j Bolt 镜像落库）与
  `sqlite_store.py`（显式单机口径）；`create_store()` 按 `GRAPH_ENGINE_STORE_BACKEND` 选择，显式 Neo4j 连接失败即启动失败。
  驱动走 `requirements-neo4j.txt`（Dockerfile 单独一层，勿并进 `requirements.txt`：会失效数 GB 依赖层）。
- `graph_engine/adapters/` — semantica 集成（守卫式导入）。
- `graph_engine/domain/ontology.py` + `graph_engine/adapters/ontology.py` — **本体面**（O-21 ~ O-24，
  见 `docs/设计方案-本体.md` §9）：定义视图归一 / graphSchema 推导 / 实例体检（端点 / 必填 / 基数 /
  数据类型，只报告不阻断 D4/D5）/ 候选聚合（D6 只产候选）/ 导出（json 本地、owl·turtle·shacl 走
  `semantica.ontology`，守卫式降级 `260009`）；编译产物快照按图按版本存 `graph_ontology`
  （SQLite 表 / Neo4j `:GraphEngineGraphOntology`，D1 只缓存产物不存定义）。
- `docker/` + `Dockerfile` — 单镜像部署（图引擎 + Explorer 门户 + HAProxy 代理层）；`scripts/build_docker.sh`（构建 + `docker save` 导出离线包，`--no-save` 跳过）、`scripts/docker_smoke.sh`（冒烟）。
- 新增代码按此分层放置，并保持 `docs/解决方案.md` 与接口 envelope 语义同步。

## Build, Test, and Development Commands

- 安装：`.venv/bin/pip install -e . --no-build-isolation`
- 测试：`.venv/bin/pip install -e '.[test]' --no-build-isolation` 后 `.venv/bin/python -m pytest tests -q`
- 本地启动：`graph-engine serve http`（默认 18010）/ `serve grpc` / `serve worker` / `serve mcp` /
  `serve portal`（默认 `127.0.0.1:18011`）
- Docker：`bash scripts/build_docker.sh`（构建 + 导出 `docker/images/*.tar.gz`）→ `docker compose up -d`（对外 HTTP+Portal 18180 / gRPC 18151 / stats 8406）→ `bash scripts/docker_smoke.sh`

## Coding Style & Naming Conventions

- Python：PEP 8、4 空格缩进、`snake_case`、类型注解、`from __future__ import annotations`。
- 设计/文档用中文；代码标识符与提交信息沿用现有中文风格（Conventional Commits：`feat:`/`fix:`/`docs:`/`chore:`）。
- 不引入未配置的格式化/静态检查工具；改动保持最小并与现有风格一致。

## Testing Guidelines

- 全量回归：`.venv/bin/python -m pytest tests -q`（**174 passed, 3 skipped**，覆盖 domain/存储/application/五面接口与 Explorer 门户；含本体面 `tests/test_ontology.py` 21 例、门户 `tests/test_portal.py` 6 例）。
- 客户端 SDK：`PYTHONPATH=/home/sharkyai/ikc-sdk-lib/src:sdk/python .venv/bin/python -m pytest sdk/python/tests -q`（**58 passed**，含跨仓模型绑定契约）。
- Docker 改动必须跑 `bash scripts/docker_smoke.sh`（/health、HTTP create+stat、gRPC 经 HAProxy、stats 鉴权、回环隔离、非 root）。

## 依赖契约（`ikc-sdk-lib`，跨仓归位）

- **pin**：`pyproject.toml`、`requirements.txt` 与 `sdk/python/pyproject.toml` 均以 `==` 精确 pin
  `ikc-sdk-lib==0.50.0`（Graph 引擎面共享契约：`GraphEngine*` DTO、回写项、schema / merge /
  constraints 纯规则、六个 Celery 载荷与 `QUEUE_GRAPH_ENGINE`；本体域 O-01~O-24 契约保持不变）。引擎 venv 用本地 wheel 安装：
  `.venv/bin/python -m pip install --no-index --no-deps --force-reinstall /home/sharkyai/ikc-sdk-lib/dist/ikc_sdk_lib-0.50.0-py3-none-any.whl`；
  升级须同步各处 pin + 契约测试 + 本节/`docs/解决方案.md` 说明。
- **线缆形状唯一来源**：`ikc_sdk.core.models.graph_engine`（`GraphEngine*` 引擎 DTO / 作业视图 /
  回写项）、`ikc_sdk.core.models.graph_task`（六个 Celery 载荷）、`ikc_sdk.core.{graph_schema,graph_merge,graph_constraints}`
  （schema / 合并 / 约束纯规则）、`ikc_sdk.core.models.graph` 与 `ikc_sdk.core.api.graph.*`
  （北向资产与 G-01~G-05）、`ikc_sdk.core.trace`（23 位 traceId）、`ikc_sdk.core.queues`
  （`QUEUE_GRAPH_ENGINE` / `GRAPH_ENGINE_TASK_BY_OP`）。**禁止在本仓自维护同形字段清单**；本体面另消费 `ikc_sdk.core.models.ontology`
  （`OntologyCandidate*` / `OntologyIssue` / `OntologyValidationReport` / `OntologyCoverageView` /
  `OntologyExportResult` / 问题码常量）与 `ikc_sdk.core.api.ontology.*` 请求模型。
  以上为**唯一来源，禁止在本仓自维护同形字段清单**。
- **引擎侧约定**：`domain/models.py` 的 `to_dict()`/`from_dict()` 经 sdk 模型校验与序列化
  （`exclude_unset=True`，不注入 sdk 默认值——core 视图的 `schemaVersion`/`nodeCount`/`edgeCount`
  不出现在引擎面）；`list_nodes`/`list_edges` 输出含 `totalPages`（契约字段）；作业视图保留引擎本地态
  `status` 并给出映射后的外部态 `taskStatus`（未知态 fail-closed=FAILED）；入口 traceId 按
  `normalize_trace_id` 处理非法值（重新生成，禁止继续透传）。
- **守护测试**：服务端 `tests/test_sdk_graph_contract.py`、客户端 `sdk/python/tests/test_sdk_binding.py`；
  SDK 契约 `ikc-sdk-lib/tests/test_core_v035.py`。
- **接口保留**：HTTP / gRPC / Celery / MCP / CLI 五面全部保留并共用 application 层；新增 SDK/Celery
  归位不删除或冻结任何入口。`sdk/python/semantica_graph_sdk/models/graph.py` 仅作旧类名兼容重导出。

## GitHub Projects Sync (PROJ-SEMANTICA-0001)

- Target board: https://github.com/users/shark8848/projects/5（用户级 Projects v2，标题 "@shark8848's semantica-graph-server project"）。
- Auth: Classic PAT（`project` scope）写入 `/tmp/gh_token`（chmod 600），并在 `~/.gh_token` 留持久副本
  （`/tmp` 重启会清空；`scripts/sync-github-projects.sh` 依次回退读取，同一令牌可复用于其它项目）；
  **两个位置均禁止入库**；fine-grained PAT 无法访问用户级 Projects v2。
- 最近同步：2026-10-18（`bash scripts/sync-github-projects.sh docs/project-board.tsv` →
  `ok=24 updated=23 fail=0`，新增「Semantica Explorer 门户接入」「本体编辑器画布式交互与 Portal 外观设置」
  等条目；当前 TSV 共 24 条）。
- 条目清单（契约的一部分）：`docs/project-board.tsv`，格式 `标题<TAB>状态<TAB>优先级`；
  状态 ∈ `未开始|进行中|已完成`（看板选项为英文，按别名映射 Backlog / In progress / Done），
  优先级 ∈ `P0|P1|P2`（可空）。
- 同步：`bash scripts/sync-github-projects.sh docs/project-board.tsv`（按标题幂等 upsert，缺则创建、存在只更新）。
- 流程：改 TSV → 同步 → 将 TSV 与脚本/契约一起提交。

## 发布契约（PyPI，只发布 SDK）

- **只发布 SDK 包**：`sdk/python`（dist 名 `semantica-graph-sdk`）；服务端包 `graph-engine` 不发布到 PyPI
  （以 wheel/镜像分发，见 §Build, Test, and Development Commands 与 `docs/deploy*`）。
- **凭据**：`/home/sharkyai/PyUploadX/config/pypi.env`（变量 `PYUPX_PYPI_USERNAME` / `PYUPX_PYPI_TOKEN` /
  `PYUPX_PYPI_REPOSITORY_URL`，PyPI 账号级 token；页面 https://upload.pypi.org/legacy/）。**凭据禁止入库**，
  命令中通过 `source` 注入环境变量、不回显。
- **发布流程**：`python -m build`（wheel + sdist）→ `twine upload`；上传前必须跑
  `.venv/bin/python -m pytest tests sdk/python/tests -q`，并做 **sdist 解包重建 wheel** 校验
  （确认重建产物仍含完整包，避免 ikc-core-sdk 曾出现的 `force-include` 失效问题）。
- **发布后**：用全新 venv `pip install "semantica-graph-sdk==<version>"` 做端到端验收，并同步本文档、
  `sdk/python/README.md` 与 `docs/project-board.tsv` 的版本/状态记录。

## Push / Remote Contract

- `origin`：`git@github.com:shark8848/semantica-graph-server.git`（已验证 SSH 22/443 均连通）。
- 直接推 `main`（direct-push，无 PR），与 `/home/open-ikc`、`/home/ontolith` 工作流一致。
- 推送前用 `git remote -v` 核对远端，勿改回内部镜像地址。

## 委派执行契约（PROJ-SEMANTICA-0002：qoderclicn / jscode 常态委派）

- 看板剩余任务中的**简单/轻量实现类任务默认委派给本机 agent 执行**，候选执行方：
  - **qoderclicn**（QoderCN CLI，入口 `/home/sharkyai/.local/bin/qoderclicn`，非交互 `-p/--print`）；
  - **jscode**（入口 `/home/sharkyai/.nvm/versions/node/v24.20.0/bin/jscode`，`jscode run "<任务说明>" --dir <repo>`）。
  两者任一可用即委派；可并行时以 `--worktree <name>` 隔离，或拆分不重叠写文件范围。
  Codex 会话负责编排、评审、复验、提交与看板同步（git 写操作、GitHub Projects 同步默认不委托）。
- **委派范围只限三类**：写代码、写文档、单元测试。**以下任务一律不委派**：
  - 复杂构建/重活（Docker 镜像构建、`docker compose up`、重量级编译/打包、CI 类全流程）；
  - 系统级/网络级操作（pip 安装卸载、依赖升级、端口/服务管理、sudo、下载大文件）；
  - 部署与生产变更、需要外部凭据/机密的操作、不可逆数据操作。
  上述任务留在 Codex 会话内执行（逐条申请人工批准），或输出为"待人工执行"清单。
- 委派调用范式（非交互、单仓库直接执行）：
  `qoderclicn -p "<任务说明>" --cwd /home/sharkyai/semantica-graph-server`
  或 `jscode run "<任务说明>" --dir /home/sharkyai/semantica-graph-server`
  （权限模式按需选 `accept_edits`/`auto`（qoderclicn）或默认非危险模式（jscode，禁止默认启用
  `--dangerously-skip-permissions`）；即便高权限也只允许执行任务说明内的命令，禁止说明外的
  docker/构建/网络/系统命令）
  - 任务说明必须包含：可写文件白名单、禁止改动清单、禁止行为（git 写操作/删除数据/泄露凭据）、
    验收命令与通过标准、完成后报告格式（改动文件清单 + 关键验证输出）。
  - 需工作树隔离的并行任务用 `--worktree <name>` 起独立 worktree，完成后由 Codex 会话合并评审；
    单一 `--cwd` 任务必须限定不重叠的写文件范围。
  - 单元测试委派只允许跑仓库自带验证（如 `.venv/bin/python -m pytest tests -q`、`bash -n`）；
    禁止在委派任务里附带 Docker/pip/网络验证。
  - 涉密操作（`/tmp/gh_token` 等）禁止委托。
- 委派结果回收规则：Codex 会话必须复验（`pytest tests -q`、`bash -n`、必要时 Docker 冒烟），
  再更新 `docs/project-board.tsv` 与文档，按 Conventional Commits 提交并推送 `origin/main`。

# Semantica Graph Engine

把已安装的 `semantica`（0.6.5）封装为可对外完整服务的图引擎，统一提供
**HTTP / gRPC / Celery / MCP / CLI** 五类接口，并内置 **Semantica Knowledge Explorer Portal**；
open-ikc 的图谱服务能力可消费本引擎。

- 设计方案：`docs/解决方案.md`
- gRPC 权威契约：`proto/graph/v1/graph.proto`
- 配置样例：`config/engine.example.yaml`（全部可用环境变量覆盖）

## 快速开始

```bash
# 安装（复用当前 venv 已装包；RDF/SPARQL 依赖 pyoxigraph 已随 semantica extra 就绪）
.venv/bin/pip install -e . --no-build-isolation

# 启动 HTTP 服务（默认 18010）
graph-engine serve http

# 启动 Knowledge Explorer 门户（默认 127.0.0.1:18011）
graph-engine serve portal

# CLI 走通全链路
graph-engine graph create --name 测试图 --kb-id kb_demo \
  --schema '{"entityTypes":[{"type":"person"}],"relationTypes":[]}'
graph-engine graph build graph_xxx --records '{"entities":[{"name":"Alice","type":"person","docId":"d1"}],"relations":[]}'
graph-engine graph stat graph_xxx
graph-engine graph export graph_xxx
```

## 接口与门户

| 协议面 | 入口 | 说明 |
| --- | --- | --- |
| HTTP | `graph-engine serve http` | FastAPI，`/api/v1/graph/*`，envelope 对齐 open-ikc |
| gRPC | `graph-engine serve grpc` | `graph.v1.GraphService`，动态 descriptor 实现（离线无 grpc-tools 环境） |
| Celery | `graph-engine serve worker` 或 `ikc-celery-registrar` | 任务 `graph_engine.build / merge / deprecate_doc / export / ontology_candidates / ontology_validate_graph`，缺省队列 `graph_engine`；统一栈由 `ikc-graph-registrar-worker` 消费 |
| MCP | `graph-engine serve mcp` | stdio JSON-RPC，`initialize / tools/list / tools/call` |
| CLI | `graph-engine ...` | typer，退出码 0/1/6 约定同 open-ikc `ikc` |
| Portal | `graph-engine serve portal` | Semantica Knowledge Explorer（React + FastAPI），默认 `127.0.0.1:18011` |

### Knowledge Explorer Portal

- 复用 `semantica[explorer]` 的完整 Explorer API 与随 wheel 发布的前端静态产物，无需 Node 运行时。
- 启动时把 `GRAPH_ENGINE_PORTAL_GRAPH_ID` 指定的图谱投影为 Explorer `ContextGraph`；留空则选择存储中
  最近创建的一张图，无图时展示空图。
- `GET /api/portal/info` 查看当前图与可选图列表；`POST /api/portal/refresh?graphId=<id>` 刷新快照或切图。
- 门户左下角“设置”菜单统一提供语言与显示样式：语言支持 `EN / 中文`，可写入 `localStorage` 或用
  `?lang=en` / `?lang=zh-CN` 指定；显示样式保留默认深色，并新增浅色与护眼绿，可用 `?theme=light`
  / `?theme=green` 指定。中文语言包与主题由本仓运行时注入，不修改上游 Explorer 静态产物。
- 本体编辑器采用类节点快捷操作：悬停类节点可直接添加属性、约束或公理，右键菜单提供相同入口；
  从类节点右侧连接点拖到另一个类即可建立属性关系。选中关联后可在右侧面板编辑属性名，选中类后
  可查看并编辑/删除其约束和公理。重命名、确认和提示对话框均由门户替换为居中自定义对话框，不使用
  浏览器原生 `prompt / confirm / alert`。
- Explorer 是**只读门户**：页面内的编辑只作用于内存快照，不回写引擎；刷新后重新读取引擎存储。
- 默认只放行 `localhost` / `127.0.0.1` / `[::1]` 的 `18010`、`18011` 与 `18180`（HTTP CORS 与 WebSocket
  `Origin` 校验）；经服务器 IP 或域名访问时，用 `ALLOWED_ORIGINS=http://<host>:<port>`（逗号分隔）显式放行。
- 默认匿名可读；设置 `SEMANTICA_API_KEY` 后 Explorer REST/WebSocket 需要 `X-API-Key`。
- Docker 中门户与引擎共用 HAProxy 的 `18180` 入口：浏览器打开 `http://127.0.0.1:18180/`，引擎 API 仍为
  `http://127.0.0.1:18180/api/v1/graph/*`。

## Python SDK

应用侧集成推荐直接用 SDK（`sdk/python`，本地版本 `semantica-graph-sdk` v0.1.5，依赖 `httpx` + `ikc-sdk-lib==0.47.0`；
PyPI 现有版本仍为 0.1.2，0.1.5 发布待授权）：

```python
from semantica_graph_sdk import GraphEngineClient

with GraphEngineClient("http://127.0.0.1:18010") as client:
    graph = client.graphs.create(kbId="kb_demo", name="演示图")
    client.graphs.build(graph.graphId, docId="d1", entities=[{"name": "Alice", "type": "person"}])
    print(client.graphs.stat(graph.graphId).nodeCount)
```

- 设计文档：`docs/独立承载服务与SDK集成设计.md`；使用说明：`sdk/python/README.md`
- 覆盖 `graphs`（CRUD/建图合并/统计/查询/路径/分析/导出/SPARQL/检索）与 `jobs`（run/get/list/wait），
  同步 + 异步双客户端，统一 envelope/错误码/traceId 语义。
- 共享契约归位：graphSchema 校验、实体/关系合并、抽取约束、`GraphEngine*` DTO、回写项与六个
  Celery 载荷来自 `ikc_sdk.core`；本仓只保留 application 用例、抽取、存储与五面协议实现。
- 自测：`cd sdk/python && PYTHONPATH=. python -m pytest tests -q`；联调：`python sdk/python/examples/quickstart.py`

## 核心设计

- 分层：`interfaces`（五面 + Portal）→ `application.GraphEngineService`（用例）→ `domain`（稳定 ID/schema/合并规则）→ `persistence`（存储后端：**缺省 Neo4j**，可切 `sqlite` / `postgresql` / `mysql`）+ `adapters`（semantica）。
- 线缆形状单一来源：`ikc-sdk-lib==0.47.0`（`ikc_sdk.core.models.graph_engine` 引擎 DTO /
  `core.models.graph_task` Celery 载荷 / `core.{graph_schema,graph_merge,graph_constraints}` 纯规则 /
  `core.api.graph.*` G 域接口 / `core.trace` 23 位 traceId）——引擎只做「行 → 视图」映射与校验，
  分页壳含 `totalPages`，作业视图保留本地态 `status` 并给出外态 `taskStatus`（契约测试守护）。
- 五面共用同一 application 层，语义一致；`async=true` 建图登记 job 后由 Celery worker 执行。
  Celery 缺省队列为 `graph_engine`（与 OpenWiki 的 `openwiki_server` 独立）；任务名 / 队列 / 载荷
  分别来自 `graph_engine` 常量与 `GraphTaskPayload`，生产方不得手写裸字符串。
  终态由 `celery_app._run_job` 统一回写：成功 `success` + `result`，失败 `failed` + `error`
  （异常仍向上抛）——只在成功时回写会让失败作业停在 `pending`。
- 稳定 ID 与增量合并/证据/置信度/schema 覆盖率语义**兼容 open-ikc 现有实现**，可零成本替换其进程内 `GraphStore`。
- semantica 集成采用守卫式导入：`GraphBuilder` 建图、`GraphAnalyzer` 分析、`export` 导出；核心引擎不依赖
  `semantica.context/vector_store`。Explorer 门户仅需该包提供 `ContextGraph`，启动时对已知的 `pinecone-client`
  改名桩做局部兼容；检索链路的正式修复仍见 `docs/方案-原生MCP检索接入.md`。

## 测试

```bash
# 首次安装测试依赖（httpx2）
.venv/bin/pip install -e '.[test]' --no-build-isolation
.venv/bin/python -m pytest tests -q
```

## Docker 部署（单镜像 + HAProxy 反向代理）

- 构建统一镜像（图引擎 + Explorer 门户 + HAProxy 同容器）：`bash scripts/build_docker.sh`（默认同时导出
  `docker/images/<tag>.tar.gz` 离线包，`--no-save` 只构建）
- 启动：`docker compose up -d`（HAProxy 对外入口 HTTP+Portal `18180` / gRPC `18151` / stats `8406`；compose 栈默认
  启用容器内 Celery worker，broker/backend 指向**宿主本地 Redis**，`async=true` 建图由 worker 异步执行，
  `GET /api/v1/graph/jobs/{id}` 轮询）
- 统一栈（`ikc-demo`）不让 HTTP 容器内嵌 worker：`GRAPH_ENGINE_CELERY_EMBEDDED_WORKER=0`，HTTP 只投递；
  另起 `ikc-graph-registrar-worker` 消费 `graph_engine` 队列，broker 用 Redis db12、result backend 用 db13，
  与 Flower 监控库一致。两者必须挂载同一数据目录并使用同一 broker/backend。
- 门户：浏览器打开 `http://127.0.0.1:18180/`；可用 `GRAPH_ENGINE_PORTAL_GRAPH_ID` 固定展示某张图。
- 部署手册（本机构建 → 启动验证 → 离线镜像导出/导入 → 非 compose `docker run` → 升级回滚 → 排障）：
  `docs/本地Docker部署手册.md`；速查版：`docs/Docker部署与HAProxy.md`
- 冒烟验证：`bash scripts/docker_smoke.sh`（HTTP+Portal/gRPC/stats/回环隔离/非 root/Celery 端到端/MCP 与 CLI）
- 图存储后端 **Neo4j（缺省）**：`bash scripts/build_neo4j.sh` 准备 `ikc-neo4j:<版本>` 镜像（上游官方镜像不重编，
  缺省导出离线包）；`bash scripts/docker-run-neo4j.sh {start,status,logs,restart,stop}` 管理独立容器
  （`--restart unless-stopped`，宿主重启自动拉起；7474 Browser / 7687 Bolt）。
  引擎侧连接见 `docker/.env.example` 的 `GRAPH_ENGINE_NEO4J_*`；显式 Neo4j 不可达时启动失败。

### SQL 存储后端（PostgreSQL / MySQL 8 / SQLite）

不依赖 Neo4j 时可把图元数据存关系数据库：

```bash
# SQLite（单机/测试）
GRAPH_ENGINE_STORE_BACKEND=sqlite

# PostgreSQL
GRAPH_ENGINE_STORE_BACKEND=postgresql
GRAPH_ENGINE_DB_URL='postgresql://graph:pass@127.0.0.1:5432/graph'

# MySQL 8
GRAPH_ENGINE_STORE_BACKEND=mysql
GRAPH_ENGINE_DB_URL='mysql://graph:pass@127.0.0.1:3306/graph'
```

只设 `GRAPH_ENGINE_DB_URL` 时按 URL scheme 推断后端；两者都未设时保持缺省 Neo4j。
SQLite 只有单写者能力，生产多副本请用 PostgreSQL / MySQL。

### 富文本正文抽取

`build_from_text` 对含 HTML 结构的正文先转换为可读文本，再统一用于实体候选、LLM 增强和关系抽取。保留段落及表格行、单元格分隔，去除 script/style、标签属性和图片地址，不请求外部 URL；普通文本、Markdown 围栏和行内代码原样保留。原始文件与 Core 文档存储不变，证据 `snippet` 来自抽取正文，不生成指向原文的新 offset。

### G-06 正文双来源（text / fileId）

HTTP `/api/v1/graph/graphs/{graphId}/build` 与 Celery `graph_engine.build` 均支持正文与文件二选一：

- `text`（Celery `text`）：调用方直接提供 Markdown / 纯文本；
- `fileId`（Celery `file_id`）：平台 `up_` / `asset_` ID 由实例解析成 PyUploadX UUID 后下发；引擎按 UUID 下载 UTF-8 正文，再走同一抽取链路。两者同时提供或都不提供时拒绝构建（记录式建图是 Celery 的兼容例外）。

引擎侧通过 `PYUPLOADX_BASE_URL`、`PYUPLOADX_API_KEY` 或 `PYUPLOADX_BEARER_TOKEN`、`PYUPLOADX_STATE_DIR`、`PYUPLOADX_TIMEOUT` 连接 PyUploadX；`GRAPH_ENGINE_SOURCE_MAX_BYTES` 控制下载正文上限（缺省 20 MiB）。

2026-10-28 真实TXT大图复测与原件核验见 [工作区报告](../docs/大图复测-2026-10-27/README.md)。

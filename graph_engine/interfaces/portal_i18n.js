(() => {
  "use strict";

  const STORAGE_KEY = "ske.locale";
  const THEME_STORAGE_KEY = "ske.theme";
  const CONFIG_ID = "ske-config-menu";
  const DIALOG_ID = "ske-dialog-layer";
  const ATTRS = ["title", "placeholder", "aria-label", "alt"];
  const SKIP_SELECTOR = [
    "[data-ske-i18n-ui]",
    "script",
    "style",
    "noscript",
    "textarea",
    "pre",
    "code",
    "[contenteditable='true']",
    ".monaco-editor",
    ".cm-editor",
    ".CodeMirror",
  ].join(",");

  const ZH = Object.freeze({
    "Knowledge Explorer": "知识浏览器",
    "Semantica Knowledge Explorer": "Semantica 知识浏览器",
    "Semantica Explorer": "Semantica 浏览器",
    "Graph and vocabulary browsing": "图谱与词表浏览",
    "Query and inspect the dataset": "查询并检查数据集",
    "Decision chains and precedent review": "决策链与先例审阅",
    "Import, export, and merge workflows": "导入、导出与合并工作流",
    "Lineage and governance tooling": "血缘与治理工具",
    "Ontology Hub": "本体中心",
    "Schema governance, registry, and vocabulary management": "模式治理、注册表与词表管理",
    "Loading workspace…": "正在加载工作区…",
    "Knowledge nodes": "知识节点",
    "Relationships mapped": "已映射关系",
    "Graph modes": "图谱模式",
    "Ready to explore": "准备探索",
    "Dataset online": "数据集在线",
    "Active": "活动",
    "Standby": "待机",
    "Schemes and terms": "概念体系与术语",
    "Inference and queries": "推理与查询",
    "Chains and precedents": "决策链与先例",
    "Import and resolve": "导入与消解",
    "Lineage and ontology": "血缘与本体",
    "System Online": "系统在线",
    "Semantica v2 · Semantic Intelligence": "Semantica v2 · 语义智能",
    "Product category": "产品类别",
    "Navigate knowledge": "浏览知识",
    "like a": "，如同",
    "living system.": "生命系统。",
    "Search command, node, or concept": "搜索命令、节点或概念",
    "distance heatmap · focused view · causal path": "距离热力图 · 聚焦视图 · 因果路径",
    "Open Semantica Explorer": "打开 Semantica 浏览器",
    "Run Reasoning": "运行推理",
    "Knowledge graph preview": "知识图谱预览",
    "System status": "系统状态",
    "Workspaces": "工作区",
    "Primary Workspace": "主工作区",
    "Intelligence Layer": "智能层",
    "Distance Heatmap": "距离热力图",
    "Focused Neighborhood": "聚焦邻域",
    "Grouped Communities": "社区分组",
    "Trace Causal Path": "追踪因果路径",
    "Intelligence capabilities": "智能能力",
    "Provenance Dossier": "溯源档案",
    "Entity Dossier": "实体档案",
    "Temporal Evidence": "时间证据",
    "Distance band": "距离区间",
    "Path coherence": "路径一致性",
    "Audited": "已审计",
    "Near": "近",
    "Full graph, grouped communities, focused neighborhoods, and distance intelligence — all in one canvas.": "完整图谱、社区分组、聚焦邻域与距离智能 — 尽在同一画布。",
    "Semantica turns dense knowledge graphs into a navigable command center — discovery, reasoning, provenance, distance intelligence, and decision context, all in one interface.": "Semantica 将密集的知识图谱转化为可导航的指挥中心 — 发现、推理、溯源、距离智能与决策上下文，尽在同一界面。",
    "Browse the graph and switch views without leaving the workspace.": "浏览图谱并切换视图，无需离开工作区。",
    "Graph Studio": "图谱工作台",
    "Vocabulary Browser": "词表浏览器",
    "Query the active graph and test inference rules.": "查询当前图谱并测试推理规则。",
    "Reasoning Engine": "推理引擎",
    "SPARQL Query": "SPARQL 查询",
    "Reasoning Playground": "推理实验台",
    "SPARQL Querying": "SPARQL 查询",
    "Inspect decision chains, causal context, and precedent matches.": "检查决策链、因果上下文与先例匹配。",
    "Decision Intelligence": "决策智能",
    "Import, export, reconcile, and audit graph entities.": "导入、导出、校对并审计图谱实体。",
    "Knowledge Audit": "知识审计",
    "Import and Export": "导入与导出",
    "Diff and Merge": "差异与合并",
    "Entity Resolution": "实体消解",
    "Load, browse, edit, and govern ontologies and vocabularies.": "加载、浏览、编辑并治理本体与词表。",
    "Schema Governance": "模式治理",
    "Review provenance, lineage, ontology, and governance context.": "审阅溯源、血缘、本体与治理上下文。",
    "Graph Governance": "图谱治理",
    "PROV-O Lineage": "PROV-O 血缘",
    "KG Overview": "知识图谱概览",
    "Ontology Summary": "本体摘要",
    "Explore": "探索",
    "Analyze": "分析",
    "Analysis": "分析",
    "Camera": "相机",
    "Effects": "效果",
    "Focused": "聚焦",
    "Layout": "布局",
    "Neighbors": "邻域",
    "Pause": "暂停",
    "Utility": "工具",
    "Reload": "重新加载",
    "Fit": "适配",
    "Open exploration effects controls": "打开探索效果控制",
    "nodes ·": "节点 ·",
    "nodes": "节点",
    "edges": "边",
    "active": "活动",
    "Biomolecule": "生物分子",
    "Condition": "条件",
    "Compound": "化合物",
    "Process": "过程",
    "Other": "其他",
    "Decisions": "决策",
    "Enrich": "增强",
    "Manage": "管理",
    "Welcome": "欢迎",
    "Try Again": "重试",
    "Reload Application": "重新加载应用",
    "Something went wrong in this view.": "此视图出现问题。",
    "An unexpected problem occurred while rendering this workspace. Your data is safe, but this view cannot be displayed.": "渲染此工作区时发生意外问题。你的数据是安全的，但当前视图无法显示。",
    "This view continues to encounter a critical error. Please switch to another workspace or reload the page to restore functionality.": "此视图持续遇到严重错误。请切换到其他工作区或重新加载页面以恢复功能。",
    "Community anchor": "社区锚点",
    "No visible nodes are available for overview backbone selection.": "没有可用于概览主干选择的可见节点。",
    "No overview backbone edges met the current visibility thresholds.": "没有概览主干边满足当前可见性阈值。",
    "Active path endpoints are not available in the current graph view.": "当前图谱视图中没有可用的活动路径端点。",
    "No strict directed shortest path found in the current graph view.": "当前图谱视图中未找到严格有向最短路径。",
    "Directed pathfinding failed for the current graph snapshot.": "当前图谱快照的有向寻路失败。",
    "No visible communities in the current graph context.": "当前图谱上下文中没有可见社区。",
    "Community detection has not produced summaries yet.": "社区检测尚未生成摘要。",
    "Ready (degree-biased while betweenness is bounded for large graphs).": "就绪（大图上介数受限时偏向度中心性）。",
    "Centrality ranking is waiting for graph data.": "中心性排名正在等待图谱数据。",
    "No semantic regions are visible in the current graph context.": "当前图谱上下文中没有可见的语义区域。",
    "Selected item is not available in the current graph.": "所选项目不在当前图谱中。",
    "Grouped view is unavailable until communities can be detected.": "在检测到社区之前，分组视图不可用。",
    "Grouped view is unavailable because no community nodes could be created.": "无法创建社区节点，分组视图不可用。",
    "Layout is still settling": "布局仍在稳定中",
    "Path is off-screen": "路径位于屏幕外",
    "Disabled by path size cap": "因路径大小上限已禁用",
    "Disabled by zoom tier": "因缩放级别已禁用",
    "Disabled by toggle": "已通过开关禁用",
    "No active path": "没有活动路径",
    "No focal node": "没有焦点节点",
    "No temporal focus time": "没有时间焦点",
    "Waiting for semantic region summaries": "正在等待语义区域摘要",
    "Waiting for centrality ranking": "正在等待中心性排名",
    "Ready · local path matches traced path": "就绪 · 本地路径与追踪路径一致",
    "Ready · local directed path differs from traced path": "就绪 · 本地有向路径与追踪路径不同",
    "Waiting for a traced path": "正在等待追踪路径",
    "Waiting for community summaries": "正在等待社区摘要",
    "Panel enabled": "面板已启用",
    "Disabled in production": "生产环境已禁用",
    "Fit View": "适应视图",
    "Fit view": "适应视图",
    "Preparing graph session": "正在准备图会话",
    "Loading nodes": "正在加载节点",
    "Loading relationships": "正在加载关系",
    "Computing node styling": "正在计算节点样式",
    "Hydrating graph scene": "正在构建图谱场景",
    "Stabilizing layout": "正在稳定布局",
    "Graph ready": "图谱就绪",
    "Applying semantic color, sizing, and structural styling": "正在应用语义颜色、尺寸和结构样式",
    "Preparing renderer and hydrating graph scene": "正在准备渲染器并构建图谱场景",
    "Settling runtime layout": "正在稳定运行时布局",
    "Persisted layout": "已保存布局",
    "Preserved layout": "已保留布局",
    "Runtime layout": "运行时布局",
    "Working through this stage": "正在处理此阶段",
    "Path Pulse": "路径脉冲",
    "Path Flow": "路径流动",
    "Neighborhood Lens": "邻域透镜",
    "Local emphasis around the hovered or selected node.": "强调悬停或选中节点周围的局部区域。",
    "Temporal Emphasis": "时间强调",
    "Semantic Regions": "语义区域",
    "Quiet semantic hulls around the strongest visible topic clusters.": "围绕最强可见主题簇的柔和语义轮廓。",
    "Low-contrast density halos around the strongest visible anchors.": "围绕最强可见锚点的低对比度密度光晕。",
    "Regions Summary": "区域摘要",
    "Keep the regions and signals summary visible in the Effects panel.": "在效果面板中保持区域与信号摘要可见。",
    "Directed Pathfinding": "有向寻路",
    "Community Regions": "社区区域",
    "Detect stable Louvain communities for orientation and scene grouping.": "检测稳定的 Louvain 社区，用于定位和场景分组。",
    "Centrality Ranking": "中心性排名",
    "Rank the strongest graph anchors for labels, regions, and navigation.": "对最强图谱锚点进行排名，用于标签、区域和导航。",
    "Waiting for graph runtime": "正在等待图谱运行时",
    "Semantic regions": "语义区域",
    "Community anchors": "社区锚点",
    "Centrality leaders": "中心性领先节点",
    "Directed pathfinding": "有向寻路",
    "Local directed path ready": "本地有向路径已就绪",
    "Waiting for path context": "正在等待路径上下文",
    "Exploration effects": "探索效果",
    "Scene effects": "场景效果",
    "Graph intelligence": "图谱智能",
    "Regions and signals": "区域与信号",
    "Graph view mode": "图谱视图模式",
    "Search graph nodes": "搜索图谱节点",
    "Search for the current query": "搜索当前查询",
    "Node visual key": "节点视觉图例",
    "Select a node to inspect in Focused mode.": "选择一个节点以在聚焦模式下检查。",
    "Search failed": "搜索失败",
    "Select a Full Graph node to load semantic distance.": "选择一个完整图谱节点以加载语义距离。",
    "Semantic similarity is unavailable for this graph.": "此图谱不支持语义相似度。",
    "Selected node was not found by the semantic distance API.": "语义距离 API 未找到所选节点。",
    "No semantic neighbors were returned for this node.": "此节点没有返回语义邻居。",
    "Semantic distance could not be loaded.": "无法加载语义距离。",
    "Distance intelligence is available in Full Graph mode.": "距离智能仅在完整图谱模式下可用。",
    "Select a node to activate distance intelligence.": "选择一个节点以启用距离智能。",
    "Communities compressed into grouped structure view": "社区已压缩到分组结构视图",
    "Grouped view is unavailable for the current graph": "当前图谱不支持分组视图",
    "Grouped structure view with direct community drill-in": "可直接下钻社区的分组结构视图",
    "Toggle neighborhood panel": "切换邻域面板",
    "Toggle temporal context panel": "切换时间上下文面板",
    "Full Graph": "完整图谱",
    "Return to the full graph context": "返回完整图谱上下文",
    "Grouped View": "分组视图",
    "Compress dense structure into detected communities": "将密集结构压缩为检测到的社区",
    "Inspect the selected node in a focused local graph": "在聚焦局部图谱中检查所选节点",
    "Focused mode is unavailable for the current selection": "当前选择不支持聚焦模式",
    "Zoom In": "放大",
    "Zoom in (or scroll up on the canvas)": "放大（或在画布上向上滚动）",
    "Zoom in": "放大",
    "Zoom Out": "缩小",
    "Zoom out (or scroll down on the canvas)": "缩小（或在画布上向下滚动）",
    "Zoom out": "缩小",
    "Reset the camera to fit the whole graph": "重置视图以适配整个图谱",
    "Toggle the layout worker": "切换布局工作线程",
    "Hide lower-priority fanout around the selected node": "隐藏所选节点周围较低优先级的扇形分支",
    "Restore the collapsed local neighborhood": "恢复已折叠的局部邻域",
    "Reload the graph data": "重新加载图谱数据",
    "Reload graph data": "重新加载图谱数据",
    "Show depth-of-field fading around the selected node": "显示所选节点周围的景深渐隐",
    "Distance heatmap active (click to toggle off)": "距离热力图已启用（点击关闭）",
    "Color nodes by hop distance from selected node": "按与所选节点的跳数距离为节点着色",
    "Color edges by structural (hop) distance": "按结构（跳数）距离为边着色",
    "Color edges by semantic similarity to selected node": "按与所选节点的语义相似度为边着色",
    "Sampled for readability": "为提升可读性已采样",
    "Ego depth:": "自我网络深度：",
    "Loading semantic neighborhood...": "正在加载语义邻域...",
    "Loading inspector…": "正在加载检查器…",
    "Confidence Decay": "置信度衰减",
    "Semantic Sim.": "语义相似度",
    "Total weight:": "总权重：",
    "Selected item is not directly inspectable in the current graph.": "所选项目无法在当前图谱中直接检查。",
    "Grouped Selection": "分组选择",
    "Running…": "运行中…",
    "Run Link Prediction": "运行链接预测",
    "Provenance JSON": "溯源 JSON",
    "Optional candidate type filter, e.g. disease": "可选的候选类型过滤，例如 disease",
    "Trace Path": "追踪路径",
    "Target node ID": "目标节点 ID",
    "Candidate Links": "候选链接",
    "Source Attribution": "来源归属",
    "No explicit attribution metadata was found on this node.": "此节点没有显式归属元数据。",
    "No additional properties are attached to this node.": "此节点没有附加属性。",
    "No Tree Api Provided": "未提供树 API",
    "Provide a NodesContext": "请提供 NodesContext",
    "Provide a DnDContext": "请提供 DnDContext",
    "Upload failed:": "上传失败：",
    "Drop here…": "拖放到此处…",
    "Too many files": "文件数量过多",
    "Import Vocabulary": "导入词表",
    "Ontology & Vocabulary": "本体与词表",
    "Loading hierarchy…": "正在加载层级…",
    "No concepts found in this scheme.": "此概念体系中没有概念。",
    "Select a scheme to browse concepts.": "选择一个概念体系以浏览概念。",
    "Alternative Labels": "替代标签",
    "Narrower Concepts": "下位概念",
    "No chain steps": "没有决策链步骤",
    "No causal chain steps were found for this decision.": "未找到此决策的因果链步骤。",
    "Warning: Partial success loading decisions.": "警告：决策加载部分成功。",
    "Failed to load decisions.": "加载决策失败。",
    "Warning: Partial success loading chain.": "警告：决策链加载部分成功。",
    "No matches": "没有匹配项",
    "No decisions available in the graph.": "图谱中没有可用决策。",
    "Adjust your filter.": "调整你的过滤条件。",
    "Decision Record": "决策记录",
    "Causal Chain": "因果链",
    "Primary (keep)": "主实体（保留）",
    "Duplicate (remove)": "重复实体（移除）",
    "Scan failed": "扫描失败",
    "Warning: Partial merge.": "警告：部分合并。",
    "Detect and merge duplicate entities in the knowledge graph": "检测并合并知识图谱中的重复实体",
    "Similarity Threshold": "相似度阈值",
    "Fewer, higher confidence (0.99)": "更少、更高置信度（0.99）",
    "Scanning…": "扫描中…",
    "Run Dedup Scan": "运行去重扫描",
    "No flagged pairs": "没有标记的重复对",
    "Import & Export": "导入与导出",
    "Ingest new graph datasets or extract the current knowledge base.": "导入新的图谱数据集或导出当前知识库。",
    "Import Entities & Relations": "导入实体与关系",
    "KB — click to replace": "知识库 — 点击替换",
    "Drag & drop or click to browse": "拖放或点击浏览",
    "Uploading…": "上传中…",
    "Upload to Graph": "上传到图谱",
    "Export Graph Snapshot": "导出图谱快照",
    "What's included": "包含内容",
    "Warning: Partial success loading stats.": "警告：统计加载部分成功。",
    "Warning: Partial success loading nodes.": "警告：节点加载部分成功。",
    "Failed to load graph overview. Ensure the server is running.": "加载图谱概览失败，请确认服务器正在运行。",
    "Edge Type Breakdown": "边类型分布",
    "Top Connected Nodes (by degree)": "连接最多的节点（按度数）",
    "Warning: Partial success loading lineage.": "警告：血缘加载部分成功。",
    "Failed to load lineage.": "加载血缘失败。",
    "Enter Node ID…": "输入节点 ID…",
    "Export JSON": "导出 JSON",
    "PROV-O Lineage Viewer": "PROV-O 血缘查看器",
    "Loading concepts…": "正在加载概念…",
    "Loading schemes…": "正在加载概念体系…",
    "Concept Detail": "概念详情",
    "Warning: Partial success reasoning.": "警告：推理部分成功。",
    "Reasoning failed": "推理失败",
    "Write inferred facts to graph": "将推断事实写入图谱",
    "Inferred binary facts are added as edges": "推断出的二元事实将作为边添加",
    "Reset to defaults": "恢复默认",
    "Inference Results": "推理结果",
    "Collapse details": "折叠详情",
    "Expand details": "展开详情",
    "Document Registry": "文档注册表",
    "Audit log of all KG and Ontology mutations this session": "本次会话中所有知识图谱与本体变更的审计日志",
    "No events recorded yet": "尚未记录事件",
    "Node types": "节点类型",
    "Outgoing edges": "出边",
    "Path between": "之间的路径",
    "Warning: Partial success running query.": "警告：查询部分成功。",
    "Network error — could not reach the SPARQL endpoint.": "网络错误 — 无法连接 SPARQL 端点。",
    "Copy query": "复制查询",
    "Copied!": "已复制！",
    "Run Query": "运行查询",
    "No results": "没有结果",
    "The query returned 0 rows. Try a broader query or check your data.": "查询返回 0 行。请尝试更宽泛的查询或检查数据。",
    "Facts": "事实",
    "Rules": "规则",
    "Inference Engine": "推理引擎",
    "Forward Chaining": "前向链推理",
    "Quick Templates": "快捷模板",
    "Ready to reason": "准备推理",
    "Drug Candidate": "候选药物",
    "Gene → Disease": "基因 → 疾病",
    "Pathway Activation": "通路激活",
    "One fact per line using": "每行一个事实，使用",
    "Use": "使用",
    "form.": "表单。",
    "syntax. Falls back to internal matcher if the reasoning server is unavailable.": "语法。推理服务器不可用时回退到内置匹配器。",
    "Enter facts and rules on the left, then click Run Reasoning to see inferred statements here.": "在左侧输入事实与规则，然后点击“运行推理”，在此查看推断结果。",
    "No decision selected": "未选择决策",
    "No decisions": "没有决策",
    "Select a decision from the list to inspect its causal chain and metadata.": "从列表中选择一个决策，以检查其因果链与元数据。",
    "Filter by ID, category, outcome…": "按 ID、类别或结果筛选…",
    "Download Export": "下载导出",
    "Format": "格式",
    "or": "或",
    "Full graph snapshot: all node properties, edge weights, entity metadata and semantic groups in a standardized JSON payload.": "完整图谱快照：包含全部节点属性、边权重、实体元数据与语义分组，采用标准化 JSON 载荷。",
    "Trace": "追踪",
    "Export MD": "导出 MD",
    "Enter a Node ID in the toolbar above and click Trace to view its W3C PROV-O lineage diagram.": "在上方工具栏输入节点 ID，然后点击“追踪”查看 W3C PROV-O 血缘图。",
    "Alignments": "对齐",
    "Editor": "编辑器",
    "Health": "健康度",
    "INTERNAL": "内部",
    "EXTERNAL": "外部",
    "Versions": "版本",
    "Import from a URL, upload a file, or create a new ontology to get started. Click": "从 URL 导入、上传文件或创建新本体以开始。点击",
    "above.": "上方按钮。",
    "Control Panel": "控制面板",
    "Toggle Interactivity": "切换交互",
    "React Flow attribution": "React Flow 归属",
    "Add Axiom": "添加公理",
    "Add Class": "添加类",
    "Add Individual": "添加个体",
    "Add Property": "添加属性",
    "Add Restriction": "添加约束",
    "Auto Layout": "自动布局",
    "Mini Map": "小地图",
    "Propose": "提交提案",
    "Select ontology...": "选择本体…",
    "Press enter or space to select a node. You can then use the arrow keys to move the node around. Press delete to remove it and escape to cancel.": "按 Enter 或空格选择节点，然后使用方向键移动节点。按 Delete 删除，按 Esc 取消。",
    "Press enter or space to select an edge. You can then press delete to remove it or escape to cancel.": "按 Enter 或空格选择边，然后按 Delete 删除，或按 Esc 取消。",
    "Change Proposals": "变更提案",
    "No proposals found": "未找到提案",
    "Alignment Matrix": "对齐矩阵",
    "Settings": "设置",
    "Configuration": "配置",
    "Language": "语言",
    "Appearance": "显示样式",
    "Default": "默认",
    "Light": "浅色",
    "Green": "护眼绿",
    "Cancel": "取消",
    "Confirm": "确定",
    "Notice": "提示",
    "Edit": "编辑",
    "Enter new name:": "输入新名称：",
    "Add at least two classes before creating a property edge.": "请先添加至少两个类，再创建属性关系。",
    "Add at least one class before creating a restriction.": "请先添加至少一个类，再创建约束。",
    "Add at least one class before creating an axiom.": "请先添加至少一个类，再创建公理。",
    "Create an object property between two classes.": "在两个类之间创建对象属性。",
    "Create an object property for the new connection.": "为新连接创建对象属性。",
    "Attach an OWL restriction to a class.": "为一个类添加 OWL 约束。",
    "Record an ontology axiom in the draft.": "在草稿中记录一条本体公理。",
    "Edit Restriction": "编辑约束",
    "Update this OWL restriction.": "更新这条 OWL 约束。",
    "Edit Axiom": "编辑公理",
    "Update this ontology axiom.": "更新这条本体公理。",
    "Remove this restriction?": "删除这条约束？",
    "Remove this axiom?": "删除这条公理？",
    "Restrictions": "约束",
    "Axioms": "公理",
    "Property name": "属性名称",
    "Source class": "源类",
    "Target class": "目标类",
    "Class": "类",
    "Restriction type": "约束类型",
    "Value / target": "值 / 目标",
    "Axiom type": "公理类型",
    "Subject": "主体",
    "Object": "客体",
    "Add": "添加",
    "Please fill in all required fields": "请填写所有必填项",
    "Please select an ontology first": "请先选择一个本体",
    "Failed to save draft": "保存草稿失败",
    "Proposal approved": "提案已批准",
    "Proposal rejected": "提案已拒绝",
    "Proposal published": "提案已发布",
    "Alignments are stored in server memory and are not persisted across restarts. Export your graph or ontology to preserve recorded mappings.": "对齐记录仅保存在服务端内存中，重启后不会保留。请导出图谱或本体以保留已记录的映射。",
    "Any ontology": "任意本体",
    "Create or update alignment": "创建或更新对齐",
    "Cross-ontology mappings": "跨本体映射",
    "Manage equivalence and SKOS match relations with confidence, provenance, reviewer context, and label-based suggestions.": "管理等价关系与 SKOS 匹配关系，并记录置信度、溯源、审阅者上下文及基于标签的建议。",
    "Mappings": "映射",
    "No alignments recorded yet.": "尚未记录对齐。",
    "Provenance note": "溯源说明",
    "Recorded alignments": "已记录对齐",
    "Relation": "关系",
    "Reviewer": "审阅者",
    "Run suggestions to review ranked candidate mappings.": "运行建议以审阅排序后的候选映射。",
    "Save alignment": "保存对齐",
    "Similarity threshold": "相似度阈值",
    "Source entity URI": "源实体 URI",
    "Source ontology": "源本体",
    "Suggest alignments": "建议对齐",
    "Suggestions": "建议",
    "Target entity URI": "目标实体 URI",
    "Target ontology": "目标本体",
    "Score completeness, consistency, SHACL readiness, alignment coverage, and documentation quality for the selected ontology.": "评估所选本体的完整性、一致性、SHACL 就绪度、对齐覆盖率与文档质量。",
    "Select an ontology to compute health signals.": "选择本体以计算健康度信号。",
    "Create strict SHACL Turtle from ontology structure, inspect shape targets, run validation, and jump from violations back into the graph.": "从本体结构生成严格 SHACL Turtle，检查形状目标、运行校验，并从违规项跳回图谱。",
    "Generate or edit SHACL Turtle, then run validation.": "生成或编辑 SHACL Turtle，然后运行校验。",
    "Generate strict": "严格生成",
    "No shapes generated yet.": "尚未生成形状。",
    "Shape library": "形状库",
    "Turtle shape editor": "Turtle 形状编辑器",
    "Validate": "校验",
    "Validation report": "校验报告",
    "shapes": "形状",
    "Pause Evolution": "暂停演化",
    "Play Evolution": "播放演化",
    "Temporal Scrubber ·": "时间滑块 ·",
    "Select a node to inspect its local neighborhood.": "选择一个节点以检查其局部邻域。",
    "Collapse Neighborhood": "折叠邻域",
    "Expand Neighborhood": "展开邻域",
    "No direct neighbors are available for this node.": "此节点没有直接邻居。",
    "Temporal Context": "时间上下文",
    "Current scrubber state": "当前滑块状态",
    "Active nodes": "活动节点",
    "Partial Success:": "部分成功：",
    "Provide both source and target entity URIs.": "请提供源实体和目标实体的 URI。",
    "Could not suggest alignments.": "无法建议对齐。",
    "Ontology Health": "本体健康度",
    "Quality and governance signals": "质量与治理信号",
    "Total health score": "总体健康分数",
    "Export report": "导出报告",
    "Actionable issues": "可处理问题",
    "Preview ready": "预览就绪",
    "Estimated triples": "预计三元组数",
    "Unknown error": "未知错误",
    "Preview failed": "预览失败",
    "Could not fetch preview": "无法获取预览",
    "Load failed": "加载失败",
    "Ontology URL": "本体 URL",
    "Fetch Preview": "获取预览",
    "Advanced options": "高级选项",
    "Format override": "格式覆盖",
    "Drop a file here or": "将文件拖放到此处或",
    "browse": "浏览",
    "Browse": "浏览",
    "Create Ontology": "创建本体",
    "e.g. internal, draft": "例如 internal、draft",
    "Ontology loaded successfully —": "本体加载成功 —",
    "Loading…": "加载中…",
    "Load File": "加载文件",
    "From Scratch": "从零创建",
    "From Data": "从数据创建",
    "From Text": "从文本创建",
    "Display Name *": "显示名称 *",
    "My Ontology": "我的本体",
    "Namespace URI *": "命名空间 URI *",
    "Optional description": "可选描述",
    "Tags (comma-separated)": "标签（逗号分隔）",
    "Sample Data (JSON or CSV)": "示例数据（JSON 或 CSV）",
    "Schema Requirements (natural language)": "模式要求（自然语言）",
    "Load Ontology": "加载本体",
    "Import from URL, upload a file, or create a new ontology": "从 URL 导入、上传文件或创建新本体",
    "URL Import": "URL 导入",
    "File Upload": "文件上传",
    "Create New": "新建",
    "Not found": "未找到",
    "Warning: Partial success loading entity.": "警告：实体加载部分成功。",
    "Entity Detail": "实体详情",
    "Superclasses / Broader": "父类 / 上位概念",
    "Subclasses / Narrower": "子类 / 下位概念",
    "Source Ontology": "来源本体",
    "Search classes, properties, concepts…": "搜索类、属性、概念…",
    "Type to search across all loaded ontologies": "输入以搜索所有已加载本体",
    "Concept not found": "未找到概念",
    "Warning: Partial success loading concept.": "警告：概念加载部分成功。",
    "Warning: Partial success loading hierarchy.": "警告：层级加载部分成功。",
    "Failed to load hierarchy.": "加载层级失败。",
    "No concepts in this scheme": "此概念体系中没有概念",
    "Warning: Partial success loading schemes.": "警告：概念体系加载部分成功。",
    "Search labels and definitions…": "搜索标签与定义…",
    "No SKOS concept schemes found": "未找到 SKOS 概念体系",
    "Import a SKOS vocabulary to browse concepts here": "导入 SKOS 词表以在此浏览概念",
    "Re-fetch from source URL": "从源 URL 重新获取",
    "Remove from registry": "从注册表移除",
    "Warning: Partial success loading registry.": "警告：注册表加载部分成功。",
    "Failed to load ontology registry": "加载本体注册表失败",
    "Toggle failed": "切换失败",
    "Could not toggle ontology": "无法切换本体",
    "Refresh failed": "刷新失败",
    "Ontology refreshed": "本体已刷新",
    "Refresh failed — check source URL": "刷新失败 — 检查源 URL",
    "Remove failed": "移除失败",
    "Removed from registry": "已从注册表移除",
    "Could not remove ontology": "无法移除本体",
    "Search ontologies by name, URI, or namespace…": "按名称、URI 或命名空间搜索本体…",
    "Entity Search": "实体搜索",
    "Loading registry…": "正在加载注册表…",
    "No ontologies match your search": "没有匹配搜索的本体",
    "No ontologies loaded yet": "尚未加载本体",
    "Try a different search term or clear the filter.": "尝试其他搜索词或清除过滤条件。",
    "Add at least two classes before creating a property edge.": "创建属性边之前至少添加两个类。",
    "Please select an ontology first": "请先选择一个本体",
    "Visual editor changes": "可视化编辑器变更",
    "Failed to save draft:": "保存草稿失败：",
    "Failed to save draft": "保存草稿失败",
    "Enter new name:": "输入新名称：",
    "Active ontology": "当前本体",
    "Property Details": "属性详情",
    "Class Details": "类详情",
    "Could not generate SHACL.": "无法生成 SHACL。",
    "Untargeted shapes": "未定位形状",
    "SHACL Studio": "SHACL 工作台",
    "Generate, edit, and validate shapes": "生成、编辑并校验形状",
    "Click to load this shape into the editor": "点击将此形状加载到编辑器",
    "Warning: Partial success loading versions.": "警告：版本加载部分成功。",
    "Failed to load versions.": "加载版本失败。",
    "Failed to load proposals.": "加载提案失败。",
    "Failed to approve proposal.": "批准提案失败。",
    "Failed to reject proposal.": "拒绝提案失败。",
    "Failed to publish proposal.": "发布提案失败。",
    "Warning: Partial success comparing versions.": "警告：版本比较部分成功。",
    "Failed to compare versions.": "比较版本失败。",
    "Versions & Change Proposals": "版本与变更提案",
    "Ontology URI": "本体 URI",
    "Version History": "版本历史",
    "No versions found": "未找到版本",
    "Search": "搜索",
    "Filter": "过滤",
    "Reset": "重置",
    "Apply": "应用",
    "Cancel": "取消",
    "Save": "保存",
    "Delete": "删除",
    "Rename": "重命名",
    "Edit": "编辑",
    "Close": "关闭",
    "Add": "添加",
    "Remove": "移除",
    "Create": "创建",
    "Load": "加载",
    "Import": "导入",
    "Export": "导出",
    "Refresh": "刷新",
    "Copy": "复制",
    "Download": "下载",
    "Upload": "上传",
    "Run": "运行",
    "Query": "查询",
    "View": "视图",
    "Show": "显示",
    "Hide": "隐藏",
    "Status": "状态",
    "Name": "名称",
    "Type": "类型",
    "Value": "值",
    "Properties": "属性",
    "Evidence": "证据",
    "Confidence": "置信度",
    "Tags": "标签",
    "Aliases": "别名",
    "Relations": "关系",
    "Nodes": "节点",
    "Edges": "边",
    "Graph": "图谱",
    "Overview": "概览",
    "Details": "详情",
    "Settings": "设置",
    "Language": "语言",
    "English": "英文",
    "Chinese": "中文",
    "Loading...": "加载中...",
    "No data": "没有数据",
    "No results.": "没有结果。",
    "Previous": "上一页",
    "Next": "下一页",
    "Page": "页",
    "All": "全部",
    "Any": "任意",
    "None": "无",
    "Yes": "是",
    "No": "否",
    "Actions": "操作",
    "Description": "描述",
    "Summary": "摘要",
    "Source": "来源",
    "Target": "目标",
    "Label": "标签",
    "Weight": "权重",
    "Degree": "度数",
    "Community": "社区",
    "Centrality": "中心性",
    "Path": "路径",
    "Timeline": "时间线",
    "Temporal": "时间",
    "Provenance": "溯源",
    "Lineage": "血缘",
    "Ontology": "本体",
    "Vocabulary": "词表",
    "Registry": "注册表",
    "Reasoning": "推理",
    "Results": "结果",
    "Error": "错误",
    "Warning": "警告",
    "Success": "成功",
    "Enabled": "已启用",
    "Disabled": "已禁用",
    "Ready": "就绪",
    "Online": "在线",
    "Offline": "离线"
  });

  const WEEKDAYS = Object.freeze({
    sunday: "星期日",
    monday: "星期一",
    tuesday: "星期二",
    wednesday: "星期三",
    thursday: "星期四",
    friday: "星期五",
    saturday: "星期六",
  });

  const MONTHS = Object.freeze({
    january: "1月",
    february: "2月",
    march: "3月",
    april: "4月",
    may: "5月",
    june: "6月",
    july: "7月",
    august: "8月",
    september: "9月",
    october: "10月",
    november: "11月",
    december: "12月",
  });

  const PATTERNS = [
    [/^([\d,]+)\s+nodes?$/i, (m) => `${m[1]} 个节点`],
    [/^([\d,]+)\s+edges?$/i, (m) => `${m[1]} 条边`],
    [/^([\d,]+)\s+relationships?$/i, (m) => `${m[1]} 条关系`],
    [/^([\d,]+)\s+results?$/i, (m) => `${m[1]} 条结果`],
    [/^([\d,]+)\s+items?$/i, (m) => `${m[1]} 项`],
    [/^([\d,]+)\s+selected$/i, (m) => `已选择 ${m[1]} 项`],
    [/^([\d,]+)\s+types?$/i, (m) => `${m[1]} 种类型`],
    [/^([\d,]+)\s+classes?$/i, (m) => `${m[1]} 个类`],
    [/^([\d,]+)\s+properties$/i, (m) => `${m[1]} 个属性`],
    [/^([\d,]+)\s+concepts?$/i, (m) => `${m[1]} 个概念`],
    [/^([\d,]+)\s+ontologies$/i, (m) => `${m[1]} 个本体`],
    [/^([\d,]+)\s+versions?$/i, (m) => `${m[1]} 个版本`],
    [/^([\d,]+)\s+proposals?$/i, (m) => `${m[1]} 个提案`],
    [/^([\d,]+)\s+rows?$/i, (m) => `${m[1]} 行`],
    [/^([\d,]+)\s+triples?$/i, (m) => `${m[1]} 个三元组`],
    [/^([\d,]+)\s+documents?$/i, (m) => `${m[1]} 个文档`],
    [/^([\d,]+)\s+pages?$/i, (m) => `${m[1]} 页`],
    [/^([\d,]+)\s+chunks?$/i, (m) => `${m[1]} 个片段`],
    [/^([\d.]+)%\s+coverage$/i, (m) => `${m[1]}% 覆盖率`],
    [/^Page ([\d,]+) of ([\d,]+)$/i, (m) => `第 ${m[1]} / ${m[2]} 页`],
    [/^Showing ([\d,\-]+) of ([\d,]+)$/i, (m) => `显示 ${m[1]} / ${m[2]}`],
    [/^No results for "(.+)"$/i, (m) => `未找到“${m[1]}”`],
    [/^No results for (.+)$/i, (m) => `未找到 ${m[1]}`],
    [/^File is larger than\s*(.*)$/i, (m) => `文件大于 ${m[1]}`],
    [/^File is smaller than\s*(.*)$/i, (m) => `文件小于 ${m[1]}`],
    [/^File type must be\s*(.*)$/i, (m) => `文件类型必须为 ${m[1]}`],
    [/^one of\s*(.*)$/i, (m) => `以下之一：${m[1]}`],
    [/^Ego depth:\s*(.*)$/i, (m) => `自我网络深度：${m[1]}`],
    [/^Ontology loaded successfully —\s*(.*)$/i, (m) => `本体加载成功 — ${m[1]}`],
    [/^Remove "(.+)" from the registry\?$/i, (m) => `从注册表中移除“${m[1]}”？`],
    [/^Draft saved:\s*(.+)$/i, (m) => `草稿已保存：${m[1]}`],
    [/^Property added:\s*(.+)$/i, (m) => `已添加属性：${m[1]}`],
    [/^Restriction added:\s*(.+)$/i, (m) => `已添加约束：${m[1]}`],
    [/^Axiom added:\s*(.+)$/i, (m) => `已添加公理：${m[1]}`],
    [/^Failed to approve proposal \((\d+)\)$/i, (m) => `批准提案失败（${m[1]}）`],
    [/^Failed to reject proposal \((\d+)\)$/i, (m) => `拒绝提案失败（${m[1]}）`],
    [/^Failed to publish proposal \((\d+)\)$/i, (m) => `发布提案失败（${m[1]}）`],
    [/^Temporal Scrubber ·\s*(.*)$/i, (m) => `时间滑块 · ${m[1]}`],
    [
      /^Time:\s*(\w+),\s*(\w+)\s+(\d+)(?:st|nd|rd|th)\s+(\d{4}),\s*(\d{2}:\d{2}:\d{2})$/i,
      (m) =>
        `时间：${WEEKDAYS[m[1].toLowerCase()] || m[1]}，${
          MONTHS[m[2].toLowerCase()] || m[2]
        }${m[3]}日 ${m[4]} ${m[5]}`,
    ],
    [/^Time:\s*(.*)$/i, (m) => `时间：${m[1]}`],
  ];

  const textRecords = new Map();
  const attrRecords = new Map();
  let locale = "en";
  let theme = "default";
  let observer = null;
  let originalTitle = "";

  function normalizeLocale(value) {
    const raw = String(value || "").trim().toLowerCase();
    if (raw === "zh" || raw === "cn" || raw.startsWith("zh-")) return "zh-CN";
    if (raw === "en" || raw.startsWith("en-")) return "en";
    return "";
  }

  function translateString(value) {
    const leading = value.match(/^\s*/)[0];
    const trailing = value.match(/\s*$/)[0];
    const core = value.slice(leading.length, value.length - trailing.length);
    if (!core) return value;
    let translated = ZH[core];
    if (!translated) {
      for (const [pattern, render] of PATTERNS) {
        const match = core.match(pattern);
        if (match) {
          translated = render(match);
          break;
        }
      }
    }
    if (!translated || translated === core) return value;
    return leading + translated + trailing;
  }

  function isSkipped(element) {
    return Boolean(element && element.closest && element.closest(SKIP_SELECTOR));
  }

  function translateTextNode(node) {
    const parent = node.parentElement;
    if (!parent || isSkipped(parent)) return;
    const current = node.nodeValue;
    const previous = textRecords.get(node);
    if (previous && current === previous.translated) return;
    const translated = translateString(current);
    if (translated !== current) {
      textRecords.set(node, { source: current, translated });
      node.nodeValue = translated;
    } else if (previous) {
      textRecords.delete(node);
    }
  }

  function translateElementAttributes(element) {
    if (!element || !element.getAttribute || isSkipped(element)) return;
    const records = attrRecords.get(element) || {};
    for (const attribute of ATTRS) {
      const current = element.getAttribute(attribute);
      if (!current) continue;
      const previous = records[attribute];
      if (previous && current === previous.translated) continue;
      const translated = translateString(current);
      if (translated !== current) {
        records[attribute] = { source: current, translated };
        element.setAttribute(attribute, translated);
      } else if (previous) {
        delete records[attribute];
      }
    }
    if (Object.keys(records).length > 0) attrRecords.set(element, records);
  }

  function translateTree(root) {
    if (!root) return;
    if (root.nodeType === Node.TEXT_NODE) {
      translateTextNode(root);
      return;
    }
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    let node = walker.nextNode();
    while (node) {
      translateTextNode(node);
      node = walker.nextNode();
    }
  }

  function translateAttributes(root) {
    if (!root || !root.querySelectorAll) return;
    translateElementAttributes(root);
    root.querySelectorAll("*").forEach(translateElementAttributes);
  }

  function restoreTree(root) {
    if (!root) return;
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    let node = walker.nextNode();
    while (node) {
      const previous = textRecords.get(node);
      if (previous && node.nodeValue === previous.translated) node.nodeValue = previous.source;
      node = walker.nextNode();
    }
  }

  function restoreAttributes(root) {
    if (!root || !root.querySelectorAll) return;
    const elements = [root, ...root.querySelectorAll("*")];
    for (const element of elements) {
      const records = attrRecords.get(element);
      if (!records) continue;
      for (const [attribute, previous] of Object.entries(records)) {
        if (element.getAttribute(attribute) === previous.translated) {
          element.setAttribute(attribute, previous.source);
        }
      }
    }
  }

  function applyAll() {
    if (!document.body) return;
    if (observer) observer.disconnect();
    if (locale === "zh-CN") {
      translateTree(document.body);
      translateAttributes(document.body);
    } else {
      restoreTree(document.body);
      restoreAttributes(document.body);
    }
    document.documentElement.lang = locale;
    document.documentElement.dataset.skeLocale = locale;
    updateTitle();
    updateConfigMenu();
    refreshEditorSummary();
    startObserver();
  }

  function updateTitle() {
    document.title = locale === "zh-CN" ? (ZH[originalTitle] || originalTitle) : originalTitle;
  }

  function startObserver() {
    if (!observer) {
      observer = new MutationObserver((mutations) => {
        if (locale !== "zh-CN") return;
        for (const mutation of mutations) {
          if (mutation.type === "characterData") {
            translateTextNode(mutation.target);
          } else if (mutation.type === "attributes") {
            translateElementAttributes(mutation.target);
          } else {
            for (const node of mutation.addedNodes) {
              if (node.nodeType === Node.TEXT_NODE) translateTextNode(node);
              else if (node.nodeType === Node.ELEMENT_NODE) {
                translateTree(node);
                translateAttributes(node);
              }
            }
          }
        }
      });
    }
    observer.observe(document.documentElement, {
      subtree: true,
      childList: true,
      characterData: true,
      attributes: true,
      attributeFilter: ATTRS,
    });
  }

  const THEMES = Object.freeze([
    { key: "default", zh: "默认", en: "Default" },
    { key: "light", zh: "浅色", en: "Light" },
    { key: "green", zh: "护眼绿", en: "Green" },
  ]);
  let activeDialogResolve = null;
  let toastTimer = null;
  let lastEditorDiff = null;
  let configOpen = false;

  function uiText(zh, en) {
    return locale === "zh-CN" ? zh : en;
  }

  function normalizeTheme(value) {
    const raw = String(value || "").trim().toLowerCase();
    if (raw === "light" || raw === "green") return raw;
    if (raw === "default" || raw === "dark") return "default";
    return "";
  }

  function initialTheme() {
    const params = new URLSearchParams(window.location.search);
    const candidates = [params.get("theme"), readStoredTheme(), "default"];
    for (const candidate of candidates) {
      const normalized = normalizeTheme(candidate);
      if (normalized) return normalized;
    }
    return "default";
  }

  function readStoredTheme() {
    try {
      return window.localStorage.getItem(THEME_STORAGE_KEY);
    } catch {
      return "";
    }
  }

  function persistTheme(value) {
    try {
      window.localStorage.setItem(THEME_STORAGE_KEY, value);
    } catch {
      return;
    }
  }

  function applyThemeAttribute(value) {
    const root = document.documentElement;
    if (value === "default") root.removeAttribute("data-ske-theme");
    else root.dataset.skeTheme = value;
    root.style.colorScheme = value === "default" ? "" : "light";
  }

  function setTheme(value) {
    theme = normalizeTheme(value) || "default";
    persistTheme(theme);
    applyThemeAttribute(theme);
    try {
      const url = new URL(window.location.href);
      if (theme === "default") url.searchParams.delete("theme");
      else url.searchParams.set("theme", theme);
      window.history.replaceState(null, "", url);
    } catch {
      updateConfigMenu();
      return;
    }
    updateConfigMenu();
  }

  function createThemeStyle() {
    if (!document.head || document.getElementById("ske-theme-style")) return;
    const style = document.createElement("style");
    style.id = "ske-theme-style";
    style.textContent = `
      html[data-ske-theme="light"], html[data-ske-theme="light"] body{background:#eef4fb;color-scheme:light}
      html[data-ske-theme="light"] #root{filter:invert(.92) hue-rotate(180deg)}
      html[data-ske-theme="green"], html[data-ske-theme="green"] body{background:#edf5ea;color-scheme:light}
      html[data-ske-theme="green"] #root{filter:invert(.94) hue-rotate(150deg) saturate(.55) sepia(.16) brightness(1.04)}
      .react-flow{--xy-minimap-background-color:#0b1522;--xy-minimap-mask-background-color:rgba(3,9,18,.62);--xy-minimap-mask-stroke-color:#58a6ff;--xy-minimap-node-background-color:#4aa3ff;--xy-controls-button-background-color:#0b1522;--xy-controls-button-background-color-hover:#1c2733;--xy-controls-button-color:#c9d1d9;--xy-controls-button-border-color:rgba(127,208,255,.18);--xy-background-pattern-dots-color:#1d3348;--xy-edge-label-background-color:#0d1117;--xy-edge-label-color:#c9d1d9;--xy-attribution-background-color:rgba(13,17,23,.82)}
      .ske-class-node .ske-node-handle{width:10px!important;height:10px!important;border:2px solid #7fd0ff!important;background:#07111f!important;opacity:.8;transition:opacity .15s ease,box-shadow .15s ease}
      .ske-class-node:hover .ske-node-handle{opacity:1;box-shadow:0 0 0 3px rgba(127,208,255,.16)}
      .ske-node-actions{position:absolute;top:-14px;right:5px;display:flex;gap:4px;z-index:4;opacity:0;pointer-events:none;transition:opacity .15s ease}
      .ske-class-node:hover .ske-node-actions,.ske-class-node:focus-within .ske-node-actions{opacity:1;pointer-events:auto}
      .ske-node-actions button{display:grid;place-items:center;width:24px;height:24px;padding:0;border-radius:7px;border:1px solid rgba(127,208,255,.32);background:rgba(7,17,31,.96);color:#7fd0ff;font:700 13px/1 "IBM Plex Sans","Segoe UI",system-ui,sans-serif;cursor:pointer;box-shadow:0 4px 12px rgba(0,0,0,.32)}
      .ske-node-actions button:hover{background:#17324d;border-color:#7fd0ff;color:#fff}

      #${CONFIG_ID}{--cfg-bg:rgba(13,17,23,.96);--cfg-panel:#101923;--cfg-border:rgba(127,208,255,.24);--cfg-text:#ebf3ff;--cfg-dim:#8fa8c6;--cfg-accent:#58a6ff;--cfg-hover:#1c2733;position:fixed;left:14px;bottom:20px;width:59px;z-index:2147483647;font:600 12px/1.2 "IBM Plex Sans","Segoe UI",system-ui,sans-serif;user-select:none}
      html[data-ske-theme="light"] #${CONFIG_ID}{--cfg-bg:rgba(255,255,255,.97);--cfg-panel:#ffffff;--cfg-border:#cbd8e6;--cfg-text:#1d2633;--cfg-dim:#5c6b7a;--cfg-accent:#1a7bf0;--cfg-hover:#eef2f7}
      html[data-ske-theme="green"] #${CONFIG_ID}{--cfg-bg:rgba(247,251,244,.97);--cfg-panel:#f6faf4;--cfg-border:#bcd0b6;--cfg-text:#22301f;--cfg-dim:#5c6e58;--cfg-accent:#2e7d32;--cfg-hover:#dce9d8}
      #${CONFIG_ID} .cfg-trigger{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:8px;width:100%;min-height:72px;padding:0;border-radius:18px;border:1px solid transparent;background:transparent;color:var(--cfg-dim);box-shadow:none;cursor:pointer;font:inherit;letter-spacing:.02em;transition:160ms ease}
      #${CONFIG_ID} .cfg-trigger:hover{color:var(--cfg-text);background:rgba(74,163,255,.08);border-color:rgba(74,163,255,.12)}
      #${CONFIG_ID} .cfg-trigger[aria-expanded="true"]{color:var(--cfg-text);background:linear-gradient(180deg,rgba(74,163,255,.18),rgba(74,163,255,.08));border-color:rgba(127,208,255,.22);box-shadow:inset 0 1px 0 rgba(255,255,255,.08)}
      #${CONFIG_ID} .cfg-gear{width:20px;height:20px;flex:none;color:currentColor}
      #${CONFIG_ID} .cfg-trigger-label{font-size:11px;font-weight:600;line-height:normal;letter-spacing:.02em}
      #${CONFIG_ID} .cfg-panel{position:absolute;left:0;bottom:84px;width:238px;padding:14px;border-radius:14px;border:1px solid var(--cfg-border);background:var(--cfg-bg);color:var(--cfg-text);box-shadow:0 18px 44px rgba(0,0,0,.4);backdrop-filter:blur(12px)}
      #${CONFIG_ID} .cfg-panel[hidden]{display:none}
      #${CONFIG_ID} .cfg-heading{font-size:13px;font-weight:700;margin:0 0 12px}
      #${CONFIG_ID} .cfg-section + .cfg-section{margin-top:14px}
      #${CONFIG_ID} .cfg-label{font-size:10.5px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:var(--cfg-dim);margin-bottom:7px}
      #${CONFIG_ID} .cfg-options{display:flex;gap:6px}
      #${CONFIG_ID} .cfg-options button{flex:1;padding:7px 9px;border-radius:8px;border:1px solid var(--cfg-border);background:transparent;color:var(--cfg-dim);cursor:pointer;font:inherit}
      #${CONFIG_ID} .cfg-options button:hover{color:var(--cfg-text);border-color:var(--cfg-accent);background:var(--cfg-hover)}
      #${CONFIG_ID} .cfg-options button[data-active="true"]{border-color:var(--cfg-accent);background:color-mix(in srgb,var(--cfg-accent) 13%,transparent);color:var(--cfg-text)}
      #${CONFIG_ID} .cfg-themes{display:grid;gap:6px}
      #${CONFIG_ID} .cfg-theme{display:flex;align-items:center;gap:8px;width:100%;padding:7px 8px;border-radius:8px;border:1px solid transparent;background:transparent;color:var(--cfg-dim);cursor:pointer;font:inherit;text-align:left}
      #${CONFIG_ID} .cfg-theme:hover{border-color:var(--cfg-border);background:var(--cfg-hover);color:var(--cfg-text)}
      #${CONFIG_ID} .cfg-theme[data-active="true"]{border-color:var(--cfg-accent);background:color-mix(in srgb,var(--cfg-accent) 12%,transparent);color:var(--cfg-text)}
      #${CONFIG_ID} .cfg-swatch{width:24px;height:18px;border-radius:5px;border:1px solid var(--cfg-border);flex:none}
      #${CONFIG_ID} .cfg-theme[data-theme="default"] .cfg-swatch{background:linear-gradient(135deg,#0d1117 55%,#58a6ff 55%)}
      #${CONFIG_ID} .cfg-theme[data-theme="light"] .cfg-swatch{background:linear-gradient(135deg,#f8fbff 55%,#1a7bf0 55%)}
      #${CONFIG_ID} .cfg-theme[data-theme="green"] .cfg-swatch{background:linear-gradient(135deg,#f6faf4 55%,#2e7d32 55%)}

      #${DIALOG_ID}{--dlg-bg:#111923;--dlg-border:rgba(127,208,255,.26);--dlg-text:#e6edf3;--dlg-dim:#8b98a6;--dlg-accent:#58a6ff;--dlg-hover:#1c2733;position:fixed;inset:0;z-index:2147483646;display:flex;align-items:center;justify-content:center;padding:24px;background:rgba(2,8,16,.62);backdrop-filter:blur(4px);font:400 14px/1.5 "IBM Plex Sans","Segoe UI",system-ui,sans-serif}
      html[data-ske-theme="light"] #${DIALOG_ID}{--dlg-bg:#ffffff;--dlg-border:#cbd8e6;--dlg-text:#1d2633;--dlg-dim:#5c6b7a;--dlg-accent:#1a7bf0;--dlg-hover:#eef2f7}
      html[data-ske-theme="green"] #${DIALOG_ID}{--dlg-bg:#f6faf4;--dlg-border:#bcd0b6;--dlg-text:#22301f;--dlg-dim:#5c6e58;--dlg-accent:#2e7d32;--dlg-hover:#dce9d8}
      #${DIALOG_ID}[hidden]{display:none}
      #${DIALOG_ID} .dlg-card{width:min(440px,calc(100vw - 48px));max-height:calc(100vh - 48px);overflow:auto;padding:20px;border-radius:16px;border:1px solid var(--dlg-border);background:var(--dlg-bg);color:var(--dlg-text);box-shadow:0 24px 70px rgba(0,0,0,.5)}
      #${DIALOG_ID} .dlg-head{display:flex;align-items:center;justify-content:space-between;gap:16px;margin-bottom:12px}
      #${DIALOG_ID} .dlg-title{margin:0;font-size:16px;font-weight:700}
      #${DIALOG_ID} .dlg-close{border:0;background:transparent;color:var(--dlg-dim);cursor:pointer;font:18px/1 inherit;padding:4px;border-radius:6px}
      #${DIALOG_ID} .dlg-close:hover{color:var(--dlg-text);background:var(--dlg-hover)}
      #${DIALOG_ID} .dlg-message{white-space:pre-wrap;overflow-wrap:anywhere;color:var(--dlg-text);margin-bottom:14px}
      #${DIALOG_ID} .dlg-input{width:100%;padding:9px 11px;border-radius:9px;border:1px solid var(--dlg-border);background:var(--dlg-hover);color:var(--dlg-text);font:inherit;outline:none}
      #${DIALOG_ID} .dlg-input:focus{border-color:var(--dlg-accent);box-shadow:0 0 0 3px color-mix(in srgb,var(--dlg-accent) 20%,transparent)}
      #${DIALOG_ID} .dlg-input[hidden],#${DIALOG_ID} .dlg-form[hidden]{display:none}
      #${DIALOG_ID} .dlg-form{display:grid;gap:12px}
      #${DIALOG_ID} .dlg-field{display:grid;gap:6px}
      #${DIALOG_ID} .dlg-field label{font-size:12px;font-weight:600;color:var(--dlg-dim)}
      #${DIALOG_ID} .dlg-field input,#${DIALOG_ID} .dlg-field select{width:100%;padding:9px 11px;border-radius:9px;border:1px solid var(--dlg-border);background:var(--dlg-hover);color:var(--dlg-text);font:inherit;outline:none}
      #${DIALOG_ID} .dlg-field input:focus,#${DIALOG_ID} .dlg-field select:focus{border-color:var(--dlg-accent);box-shadow:0 0 0 3px color-mix(in srgb,var(--dlg-accent) 20%,transparent)}
      #${DIALOG_ID} .dlg-error{padding:8px 10px;border-radius:8px;border:1px solid rgba(224,86,86,.42);background:rgba(224,86,86,.1);color:#ff9daf;font-size:12px}
      #${DIALOG_ID} .dlg-error[hidden]{display:none}
      #${DIALOG_ID} .dlg-actions{display:flex;justify-content:flex-end;gap:8px;margin-top:18px}
      #${DIALOG_ID} .dlg-actions button{padding:8px 15px;border-radius:9px;border:1px solid var(--dlg-border);background:transparent;color:var(--dlg-text);cursor:pointer;font:600 13px/1.2 inherit}
      #${DIALOG_ID} .dlg-actions button:hover{background:var(--dlg-hover);border-color:var(--dlg-accent)}
      #${DIALOG_ID} .dlg-actions button[data-action="confirm"]{background:var(--dlg-accent);border-color:var(--dlg-accent);color:#06111f}

      #ske-toast{position:fixed;left:50%;bottom:28px;z-index:2147483647;max-width:min(560px,calc(100vw - 48px));padding:10px 15px;border-radius:10px;border:1px solid rgba(127,208,255,.3);background:rgba(13,17,23,.96);color:#e6edf3;box-shadow:0 14px 36px rgba(0,0,0,.42);font:600 13px/1.4 "IBM Plex Sans","Segoe UI",system-ui,sans-serif;pointer-events:none;opacity:0;transform:translate(-50%,8px);transition:opacity .16s ease,transform .16s ease}
      #ske-toast[data-visible="true"]{opacity:1;transform:translate(-50%,0)}
      html[data-ske-theme="light"] #ske-toast{border-color:#cbd8e6;background:rgba(255,255,255,.98);color:#1d2633}
      html[data-ske-theme="green"] #ske-toast{border-color:#bcd0b6;background:rgba(246,250,244,.98);color:#22301f}
    `;
    document.head.appendChild(style);
  }

  function createConfigMenu() {
    if (!document.body || document.getElementById(CONFIG_ID)) return;
    const host = document.createElement("div");
    host.id = CONFIG_ID;
    host.dataset.skeI18nUi = "1";
    host.innerHTML = `
      <button class="nav-button cfg-trigger" type="button" aria-haspopup="true" aria-expanded="false">
        <svg class="cfg-gear" xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"/><circle cx="12" cy="12" r="3"/></svg>
        <span class="cfg-trigger-label"></span>
      </button>
      <div class="cfg-panel" role="dialog" aria-modal="false" hidden>
        <div class="cfg-heading"></div>
        <div class="cfg-section">
          <div class="cfg-label" data-label="language"></div>
          <div class="cfg-options">
            <button type="button" data-locale="en">EN</button>
            <button type="button" data-locale="zh-CN">中文</button>
          </div>
        </div>
        <div class="cfg-section">
          <div class="cfg-label" data-label="appearance"></div>
          <div class="cfg-themes">
            ${THEMES.map(
              (item) =>
                `<button type="button" class="cfg-theme" data-theme="${item.key}"><span class="cfg-swatch"></span><span class="cfg-theme-label"></span></button>`,
            ).join("")}
          </div>
        </div>
      </div>
    `;
    const trigger = host.querySelector(".cfg-trigger");
    const panel = host.querySelector(".cfg-panel");
    trigger.addEventListener("click", (event) => {
      event.stopPropagation();
      configOpen = !configOpen;
      panel.hidden = !configOpen;
      trigger.setAttribute("aria-expanded", configOpen ? "true" : "false");
    });
    host.querySelectorAll("button[data-locale]").forEach((button) => {
      button.addEventListener("click", () => setLocale(button.dataset.locale));
    });
    host.querySelectorAll("button[data-theme]").forEach((button) => {
      button.addEventListener("click", () => setTheme(button.dataset.theme));
    });
    document.addEventListener("click", (event) => {
      if (!host.contains(event.target)) {
        configOpen = false;
        panel.hidden = true;
        trigger.setAttribute("aria-expanded", "false");
      }
    });
    document.addEventListener("keydown", (event) => {
      if (event.key !== "Escape" || !configOpen) return;
      configOpen = false;
      panel.hidden = true;
      trigger.setAttribute("aria-expanded", "false");
    });
    document.body.appendChild(host);
  }

  function updateConfigMenu() {
    const host = document.getElementById(CONFIG_ID);
    if (!host) return;
    const trigger = host.querySelector(".cfg-trigger");
    const panel = host.querySelector(".cfg-panel");
    trigger.setAttribute("aria-label", uiText("设置", "Settings"));
    trigger.title = uiText("设置", "Settings");
    host.querySelector(".cfg-trigger-label").textContent = uiText("设置", "Settings");
    host.querySelector(".cfg-heading").textContent = uiText("配置", "Configuration");
    host.querySelector('[data-label="language"]').textContent = uiText("语言", "Language");
    host.querySelector('[data-label="appearance"]').textContent = uiText("显示样式", "Appearance");
    host.querySelectorAll("button[data-locale]").forEach((button) => {
      const active = button.dataset.locale === locale;
      button.dataset.active = active ? "true" : "false";
      button.setAttribute("aria-pressed", active ? "true" : "false");
    });
    host.querySelectorAll("button[data-theme]").forEach((button) => {
      const item = THEMES.find((entry) => entry.key === button.dataset.theme);
      const active = button.dataset.theme === theme;
      button.dataset.active = active ? "true" : "false";
      button.setAttribute("aria-pressed", active ? "true" : "false");
      button.title = item ? uiText(item.zh, item.en) : button.dataset.theme;
      button.querySelector(".cfg-theme-label").textContent = item
        ? uiText(item.zh, item.en)
        : button.dataset.theme;
    });
    panel.hidden = !configOpen;
  }

  function ensureDialogLayer() {
    let layer = document.getElementById(DIALOG_ID);
    if (layer) return layer;
    layer = document.createElement("div");
    layer.id = DIALOG_ID;
    layer.dataset.skeI18nUi = "1";
    layer.hidden = true;
    layer.innerHTML = `
      <div class="dlg-card" role="dialog" aria-modal="true" aria-labelledby="ske-dialog-title">
        <div class="dlg-head">
          <h2 class="dlg-title" id="ske-dialog-title"></h2>
          <button class="dlg-close" type="button">×</button>
        </div>
        <div class="dlg-message"></div>
        <input class="dlg-input" type="text" autocomplete="off" />
        <div class="dlg-form" hidden></div>
        <div class="dlg-error" hidden></div>
        <div class="dlg-actions">
          <button type="button" data-action="cancel"></button>
          <button type="button" data-action="confirm"></button>
        </div>
      </div>
    `;
    layer.querySelector(".dlg-close").addEventListener("click", () => closeDialog(null));
    layer.querySelector('[data-action="cancel"]').addEventListener("click", () => closeDialog(null));
    layer.querySelector('[data-action="confirm"]').addEventListener("click", () => submitDialog());
    layer.addEventListener("click", (event) => {
      if (event.target === layer) closeDialog(null);
    });
    layer.addEventListener("keydown", (event) => {
      if (layer.hidden) return;
      if (event.key === "Escape") {
        event.preventDefault();
        closeDialog(null);
      } else if (event.key === "Enter") {
        event.preventDefault();
        submitDialog();
      }
    });
    document.body.appendChild(layer);
    return layer;
  }

  function submitDialog() {
    const layer = document.getElementById(DIALOG_ID);
    if (!layer || layer.hidden) return;
    if (layer.dataset.kind === "form") {
      const values = {};
      const fields = layer.__skeFormFields || [];
      const error = layer.querySelector(".dlg-error");
      for (const field of fields) {
        const control = layer.querySelector(`[name="${field.name}"]`);
        const value = control ? String(control.value || "").trim() : "";
        if (field.required && !value) {
          error.textContent = uiText("请填写所有必填项", "Please fill in all required fields");
          error.hidden = false;
          if (control) control.focus();
          return;
        }
        values[field.name] = value;
      }
      closeDialog(values);
    } else if (layer.dataset.kind === "prompt") {
      closeDialog(layer.querySelector(".dlg-input").value);
    } else if (layer.dataset.kind === "confirm") {
      closeDialog(true);
    } else {
      closeDialog(undefined);
    }
  }

  function closeDialog(value) {
    const layer = document.getElementById(DIALOG_ID);
    if (!layer || layer.hidden) return;
    layer.hidden = true;
    const resolve = activeDialogResolve;
    activeDialogResolve = null;
    if (resolve) resolve(value);
  }

  function showDialog(kind, message, defaultValue = "") {
    if (!document.body) {
      if (kind === "confirm") return Promise.resolve(false);
      if (kind === "prompt") return Promise.resolve(defaultValue || null);
      return Promise.resolve(undefined);
    }
    const layer = ensureDialogLayer();
    if (activeDialogResolve) {
      const previous = activeDialogResolve;
      activeDialogResolve = null;
      previous(null);
    }
    layer.dataset.kind = kind;
    layer.__skeFormFields = [];
    const form = layer.querySelector(".dlg-form");
    form.hidden = true;
    form.replaceChildren();
    const error = layer.querySelector(".dlg-error");
    error.hidden = true;
    error.textContent = "";
    layer.querySelector(".dlg-title").textContent =
      kind === "prompt" ? uiText("编辑", "Edit") : kind === "confirm" ? uiText("请确认", "Confirm") : uiText("提示", "Notice");
    const messageElement = layer.querySelector(".dlg-message");
    messageElement.hidden = false;
    messageElement.textContent = translateString(String(message ?? ""));
    const input = layer.querySelector(".dlg-input");
    input.hidden = kind !== "prompt";
    input.value = kind === "prompt" ? String(defaultValue ?? "") : "";
    const cancel = layer.querySelector('[data-action="cancel"]');
    cancel.hidden = kind === "alert";
    cancel.textContent = uiText("取消", "Cancel");
    const confirm = layer.querySelector('[data-action="confirm"]');
    confirm.textContent = uiText("确定", "OK");
    const close = layer.querySelector(".dlg-close");
    close.setAttribute("aria-label", uiText("关闭", "Close"));
    layer.hidden = false;
    return new Promise((resolve) => {
      activeDialogResolve = resolve;
      window.setTimeout(() => {
        if (kind === "prompt") {
          input.focus();
          input.select();
        } else {
          confirm.focus();
        }
      }, 0);
    });
  }

  function renderFormField(layer, field) {
    const wrapper = document.createElement("div");
    wrapper.className = "dlg-field";
    const label = document.createElement("label");
    label.textContent = translateString(String(field.label || field.name || ""));
    label.htmlFor = `ske-dialog-field-${field.name}`;
    let control;
    if (field.type === "select") {
      control = document.createElement("select");
      for (const option of field.options || []) {
        const element = document.createElement("option");
        element.value = String(option.value ?? "");
        element.textContent = String(option.label ?? option.value ?? "");
        control.appendChild(element);
      }
    } else {
      control = document.createElement("input");
      control.type = "text";
      control.autocomplete = "off";
    }
    control.id = label.htmlFor;
    control.name = field.name;
    control.value = String(field.value ?? "");
    control.required = Boolean(field.required);
    wrapper.append(label, control);
    layer.querySelector(".dlg-form").appendChild(wrapper);
    return control;
  }

  function showFormDialog(options) {
    if (!document.body) return Promise.resolve(null);
    const layer = ensureDialogLayer();
    if (activeDialogResolve) {
      const previous = activeDialogResolve;
      activeDialogResolve = null;
      previous(null);
    }
    layer.dataset.kind = "form";
    layer.__skeFormFields = options.fields || [];
    layer.querySelector(".dlg-title").textContent = translateString(String(options.title || "Edit"));
    const message = layer.querySelector(".dlg-message");
    message.textContent = translateString(String(options.message || ""));
    message.hidden = !options.message;
    const input = layer.querySelector(".dlg-input");
    input.hidden = true;
    input.value = "";
    const form = layer.querySelector(".dlg-form");
    form.hidden = false;
    form.replaceChildren();
    const controls = layer.__skeFormFields.map((field) => renderFormField(layer, field));
    const error = layer.querySelector(".dlg-error");
    error.hidden = true;
    error.textContent = "";
    const cancel = layer.querySelector('[data-action="cancel"]');
    cancel.hidden = false;
    cancel.textContent = translateString(String(options.cancelLabel || "Cancel"));
    const confirm = layer.querySelector('[data-action="confirm"]');
    confirm.textContent = translateString(String(options.confirmLabel || "Add"));
    const close = layer.querySelector(".dlg-close");
    close.setAttribute("aria-label", uiText("关闭", "Close"));
    layer.hidden = false;
    return new Promise((resolve) => {
      activeDialogResolve = resolve;
      window.setTimeout(() => controls[0]?.focus(), 0);
    });
  }

  function showToast(message) {
    if (!document.body) return;
    let host = document.getElementById("ske-toast");
    if (!host) {
      host = document.createElement("div");
      host.id = "ske-toast";
      host.dataset.skeI18nUi = "1";
      host.setAttribute("role", "status");
      host.setAttribute("aria-live", "polite");
      document.body.appendChild(host);
    }
    host.textContent = translateString(String(message ?? ""));
    host.dataset.visible = "true";
    if (toastTimer) window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(() => {
      host.dataset.visible = "false";
      toastTimer = null;
    }, 2600);
  }

  function editorSummary(diff) {
    const data = diff || {};
    const countChanges = (added, removed, modified) =>
      new Set([...(added || []), ...(removed || []), ...Object.keys(modified || {})]).size;
    const classes = countChanges(data.added_classes, data.removed_classes, data.modified_classes);
    const properties = countChanges(
      data.added_properties,
      data.removed_properties,
      data.modified_properties,
    );
    const restrictions =
      (data.added_restrictions || []).length + (data.removed_restrictions || []).length;
    const axioms = (data.added_axioms || []).length + (data.removed_axioms || []).length;
    const total = classes + properties + restrictions + axioms;
    return locale === "zh-CN"
      ? `变更 ${total}｜类 ${classes}｜属性 ${properties}｜约束 ${restrictions}｜公理 ${axioms}`
      : `Changes ${total} | Classes ${classes} | Properties ${properties} | Restrictions ${restrictions} | Axioms ${axioms}`;
  }

  function refreshEditorSummary() {
    const host = document.getElementById("ske-editor-summary");
    if (host && lastEditorDiff) host.textContent = editorSummary(lastEditorDiff);
  }

  globalThis.__skePortalDialog = {
    prompt: (message, defaultValue = "") => showDialog("prompt", message, defaultValue),
    confirm: (message) => showDialog("confirm", message).then(Boolean),
    alert: (message) => showDialog("alert", message).then(() => undefined),
    form: (options) => showFormDialog(options || {}),
    toast: showToast,
  };
  globalThis.__skePortalEditorSummary = (diff) => {
    lastEditorDiff = diff || {};
    return editorSummary(lastEditorDiff);
  };

  function initialLocale() {
    const params = new URLSearchParams(window.location.search);
    const candidates = [
      params.get("lang"),
      params.get("locale"),
      readStoredLocale(),
      globalThis.__SKE_DEFAULT_LOCALE__,
      navigator.language,
    ];
    for (const candidate of candidates) {
      const normalized = normalizeLocale(candidate);
      if (normalized) return normalized;
    }
    return "en";
  }

  function readStoredLocale() {
    try {
      return window.localStorage.getItem(STORAGE_KEY);
    } catch {
      return "";
    }
  }

  function persistLocale(value) {
    try {
      window.localStorage.setItem(STORAGE_KEY, value);
    } catch {
      return;
    }
  }

  function setLocale(value) {
    locale = normalizeLocale(value) || "en";
    persistLocale(locale);
    try {
      const url = new URL(window.location.href);
      url.searchParams.set("lang", locale);
      window.history.replaceState(null, "", url);
    } catch {
      return applyAll();
    }
    applyAll();
  }

  function initialize() {
    locale = initialLocale();
    theme = initialTheme();
    originalTitle = document.title;
    applyThemeAttribute(theme);
    createThemeStyle();
    createConfigMenu();
    applyAll();
  }

  globalThis.__SKE_I18N__ = {
    dictionary: ZH,
    translate: translateString,
    getLocale: () => locale,
    setLocale,
    getTheme: () => theme,
    setTheme,
    themes: THEMES,
  };

  if (typeof document === "undefined") return;
  theme = initialTheme();
  applyThemeAttribute(theme);
  createThemeStyle();
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initialize, { once: true });
  } else {
    initialize();
  }
})();

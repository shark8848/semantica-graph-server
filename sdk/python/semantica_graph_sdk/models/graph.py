"""Graph 模型兼容层。

模型定义已归位到 ``ikc_sdk.core.models.graph_engine``；本模块保留旧导入名，使既有
``semantica-graph-sdk`` 调用方无需改代码。新代码可直接使用 ``ikc_sdk`` 的规范名。
"""

from __future__ import annotations

from ikc_sdk.core.models.graph_engine import (
    GraphEngineAnalyticsResponse,
    GraphEngineBuildResult,
    GraphEngineDeleteResult,
    GraphEngineDeprecateResult,
    GraphEngineEntityListResponse,
    GraphEngineEntityView,
    GraphEngineExportResponse,
    GraphEngineGraphPath,
    GraphEngineIndexStatusResponse,
    GraphEngineJobListResponse,
    GraphEngineJobView,
    GraphEngineListResponse,
    GraphEngineMetaView,
    GraphEngineNeighborResponse,
    GraphEnginePathListResponse,
    GraphEngineRelationListResponse,
    GraphEngineRelationView,
    GraphEngineSchemaCoverage,
    GraphEngineSearchHit,
    GraphEngineSearchResponse,
    GraphEngineSemanticaMeta,
    GraphEngineSparqlResponse,
    GraphEngineStatResult,
    GraphEngineTypeCount,
)

# 旧 SDK 类名 → 共享契约类（保持既有导入与属性访问兼容）。
GraphMeta = GraphEngineMetaView
GraphListData = GraphEngineListResponse
DeleteResult = GraphEngineDeleteResult
SemanticaMeta = GraphEngineSemanticaMeta
BuildResult = GraphEngineBuildResult
DeprecateResult = GraphEngineDeprecateResult
TypeCount = GraphEngineTypeCount
SchemaCoverage = GraphEngineSchemaCoverage
StatResult = GraphEngineStatResult
Entity = GraphEngineEntityView
Relation = GraphEngineRelationView
EntityListData = GraphEngineEntityListResponse
RelationListData = GraphEngineRelationListResponse
NeighborData = GraphEngineNeighborResponse
GraphPath = GraphEngineGraphPath
PathListData = GraphEnginePathListResponse
AnalyticsData = GraphEngineAnalyticsResponse
ExportResult = GraphEngineExportResponse
SparqlResult = GraphEngineSparqlResponse
SearchHit = GraphEngineSearchHit
SearchData = GraphEngineSearchResponse
IndexStatusData = GraphEngineIndexStatusResponse
JobData = GraphEngineJobView
JobListData = GraphEngineJobListResponse

__all__ = [
    "AnalyticsData",
    "BuildResult",
    "DeleteResult",
    "DeprecateResult",
    "Entity",
    "EntityListData",
    "ExportResult",
    "GraphEngineAnalyticsResponse",
    "GraphEngineBuildResult",
    "GraphEngineDeleteResult",
    "GraphEngineDeprecateResult",
    "GraphEngineEntityListResponse",
    "GraphEngineEntityView",
    "GraphEngineExportResponse",
    "GraphEngineGraphPath",
    "GraphEngineIndexStatusResponse",
    "GraphEngineJobListResponse",
    "GraphEngineJobView",
    "GraphEngineListResponse",
    "GraphEngineMetaView",
    "GraphEngineNeighborResponse",
    "GraphEnginePathListResponse",
    "GraphEngineRelationListResponse",
    "GraphEngineRelationView",
    "GraphEngineSchemaCoverage",
    "GraphEngineSearchHit",
    "GraphEngineSearchResponse",
    "GraphEngineSemanticaMeta",
    "GraphEngineSparqlResponse",
    "GraphEngineStatResult",
    "GraphEngineTypeCount",
    "GraphListData",
    "GraphMeta",
    "GraphPath",
    "IndexStatusData",
    "JobData",
    "JobListData",
    "NeighborData",
    "PathListData",
    "Relation",
    "RelationListData",
    "SchemaCoverage",
    "SearchData",
    "SearchHit",
    "SemanticaMeta",
    "SparqlResult",
    "StatResult",
    "TypeCount",
]

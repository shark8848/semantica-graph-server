"""抽取约束适配：画像解析与收敛规则来自 ``ikc_sdk.core.graph_constraints``。

按图持久化、抽取器接线与候选应用顺序仍由本引擎 application/adapters 负责。
"""

from __future__ import annotations

from ikc_sdk.core.graph_constraints import (
    CONSTRAINTS_VERSION,
    ExtractionConstraints,
    relation_pair_key,
)

__all__ = ["CONSTRAINTS_VERSION", "ExtractionConstraints", "relation_pair_key"]

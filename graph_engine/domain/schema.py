"""graphSchema 校验适配：规则来自 ``ikc_sdk.core.graph_schema``。"""

from __future__ import annotations

from typing import Any

from ikc_sdk.core.graph_schema import (
    GraphSchemaValidationError,
    declared_entity_types,
    declared_relation_types,
    validate_entity_type as _validate_entity_type,
    validate_graph_schema as _validate_graph_schema,
    validate_relation_type as _validate_relation_type,
)

from ..errors import InvalidParamsError


def validate_graph_schema(schema: dict[str, Any] | None) -> dict[str, Any]:
    try:
        return _validate_graph_schema(schema)
    except GraphSchemaValidationError as exc:
        raise InvalidParamsError("graphSchema 非法", field=exc.field, reason=exc.reason) from exc


def validate_entity_type(schema: dict[str, Any], entity_type: str) -> None:
    try:
        _validate_entity_type(schema, entity_type)
    except GraphSchemaValidationError as exc:
        raise InvalidParamsError("实体类型未声明", field=exc.field, reason=exc.reason) from exc


def validate_relation_type(schema: dict[str, Any], relation_type: str) -> None:
    try:
        _validate_relation_type(schema, relation_type)
    except GraphSchemaValidationError as exc:
        raise InvalidParamsError("关系类型未声明", field=exc.field, reason=exc.reason) from exc


__all__ = [
    "declared_entity_types",
    "declared_relation_types",
    "validate_entity_type",
    "validate_graph_schema",
    "validate_relation_type",
]

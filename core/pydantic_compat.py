"""Pydantic v1 / v2 兼容层（Android 内置 Python 使用 v1 纯 Python 轮子）。"""
from __future__ import annotations

import pydantic

if not hasattr(pydantic.BaseModel, "model_dump"):
    def _model_dump(self, **kwargs):
        kwargs.pop("mode", None)
        return self.dict(**kwargs)

    pydantic.BaseModel.model_dump = _model_dump  # type: ignore[attr-defined]

if not hasattr(pydantic, "field_validator"):
    def field_validator(*fields, mode: str = "after", check_fields=None):
        from pydantic import validator

        return validator(
            *fields,
            pre=(mode == "before"),
            allow_reuse=True,
            check_fields=check_fields,
        )

    pydantic.field_validator = field_validator  # type: ignore[attr-defined]

if not hasattr(pydantic, "ConfigDict"):
    pydantic.ConfigDict = dict  # type: ignore[attr-defined]

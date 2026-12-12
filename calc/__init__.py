"""文字資料庫計算器（規格：docs/plan/20261212_文字資料庫規格_v0.1.md）。"""
from .expr import CalcError, parse  # noqa: F401
from .model import Model, load  # noqa: F401

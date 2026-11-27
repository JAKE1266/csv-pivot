"""csv-pivot —— 零依赖 CSV 分组透视（group by / 聚合 / 排序 / 渲染）。"""
from .core import (
    FUNCS,
    Agg,
    PivotError,
    Table,
    pivot,
    read_rows,
    sort_table,
    to_csv_text,
    to_markdown,
    to_text,
    top,
)

__version__ = "0.1.1"

__all__ = [
    "FUNCS", "Agg", "PivotError", "Table", "pivot", "read_rows",
    "sort_table", "to_csv_text", "to_markdown", "to_text", "top",
    "__version__",
]

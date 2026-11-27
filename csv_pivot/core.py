"""CSV 分组透视核心：group by → 聚合 → 排序 → 渲染。

聚合函数：count / sum / avg / min / max / first / last / uniq。
sum / avg / min / max 会把值尝试解析为数字（int 优先，其次 float）；
解析失败时抛出带行号的 PivotError。count / uniq / first / last 按原样取值。
"""
from __future__ import annotations

import csv
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

FUNCS = ("count", "sum", "avg", "min", "max", "first", "last", "uniq")


class PivotError(ValueError):
    """数据或参数错误（带行号定位）。"""


@dataclass
class Agg:
    """一个聚合定义：列、函数、输出列名（缺省为 ``列_函数``）。"""

    column: str
    func: str
    output: str = ""

    def __post_init__(self) -> None:
        if self.func not in FUNCS:
            raise PivotError(f"未知聚合函数 {self.func!r}（支持 {'/'.join(FUNCS)}）")
        if not self.output:
            self.output = f"{self.column}_{self.func}"

    @classmethod
    def parse(cls, spec: str) -> "Agg":
        """解析 ``列:函数[:输出名]`` 写法。"""
        parts = spec.split(":")
        if len(parts) == 1:
            return cls(column=parts[0], func="count")
        if len(parts) == 2:
            return cls(column=parts[0], func=parts[1])
        if len(parts) == 3:
            return cls(column=parts[0], func=parts[1], output=parts[2])
        raise PivotError(f"聚合写法应为 列:函数[:输出名]: {spec!r}")


@dataclass
class Table:
    """聚合结果：列名列表 + 行数据（列表保持顺序）。"""

    columns: list[str]
    rows: list[list] = field(default_factory=list)


def read_rows(path: str | Path) -> list[dict]:
    """读 CSV 为字典列表（首行为表头；带 BOM 兼容）。"""
    p = Path(path)
    if not p.exists():
        raise PivotError(f"文件不存在: {p}")
    with open(p, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    return rows


def _to_number(text: str, column: str, row_no: int):
    text = (text or "").strip()
    if text == "":
        return None
    try:
        return int(text)
    except ValueError:
        pass
    try:
        return float(text)
    except ValueError:
        raise PivotError(
            f"第 {row_no} 行：列 {column!r} 的值 {text!r} 无法解析为数字"
        ) from None


def _agg_value(func: str, column: str, values: list[tuple[int, str]], missing_ok: bool):
    """values 是 (行号, 原始文本) 对。"""
    if func == "count":
        return len(values)
    if func == "uniq":
        return len({v for _, v in values})
    if func in ("first", "last"):
        if not values:
            return ""
        _, text = (values[0] if func == "first" else values[-1])
        return text
    # 数值类
    numbers = []
    for row_no, text in values:
        num = _to_number(text, column, row_no)
        if num is not None:
            numbers.append(num)
    if not numbers:
        return "" if missing_ok or not values else 0
    if func == "sum":
        return sum(numbers)
    if func == "avg":
        return round(sum(numbers) / len(numbers), 2)
    if func == "min":
        return min(numbers)
    if func == "max":
        return max(numbers)
    raise PivotError(f"未知聚合函数: {func!r}")


def pivot(rows: list[dict], group: list[str], aggs: list[Agg],
          where: dict[str, str] | None = None) -> Table:
    """分组聚合。

    - ``group`` 至少 1 列；``aggs`` 至少 1 个聚合
    - ``where`` 为精确匹配过滤：列名 → 期望值（可多列同时约束）
    - 聚合列在数据中不存在 → PivotError
    """
    if not group:
        raise PivotError("至少需要一个分组列（--group）")
    if not aggs:
        raise PivotError("至少需要一个聚合（--agg）")
    columns = list(rows[0].keys()) if rows else []
    for col in group + [a.column for a in aggs if a.func != "count"]:
        if rows and col not in columns:
            raise PivotError(f"列 {col!r} 不存在（现有列：{'、'.join(columns)}）")

    filtered = []
    for row_no, row in enumerate(rows, 2):  # 首行为表头，数据从第 2 行起
        if all(str(row.get(k, "")) == v for k, v in (where or {}).items()):
            filtered.append((row_no, row))

    groups: dict[tuple, list[tuple[int, dict]]] = {}
    for row_no, row in filtered:
        key = tuple(row.get(g, "") for g in group)
        groups.setdefault(key, []).append((row_no, row))

    out_columns = list(group) + [a.output for a in aggs]
    out_rows: list[list] = []
    for key, members in groups.items():
        row_out = list(key)
        for agg in aggs:
            values = [(no, m.get(agg.column, "")) for no, m in members]
            row_out.append(_agg_value(agg.func, agg.column, values, missing_ok=True))
        out_rows.append(row_out)
    return Table(columns=out_columns, rows=out_rows)


def sort_table(table: Table, by: str, reverse: bool = False,
               numeric: bool = True) -> Table:
    """按输出列排序；``numeric=True`` 时按数值排序（不可解析的排最后）。"""
    if by not in table.columns:
        raise PivotError(f"排序列 {by!r} 不在结果中（现有列：{'、'.join(table.columns)}）")
    idx = table.columns.index(by)

    def key(row):
        v = row[idx]
        if numeric:
            if isinstance(v, (int, float)):
                return (0, float(v))
            s = str(v)
            try:
                return (0, float(s))
            except ValueError:
                return (1, s)  # 不可解析为数字的按字符串排，且排在数字之后
        return (0, str(v))

    rows = sorted(table.rows, key=key, reverse=reverse)
    return Table(columns=table.columns, rows=rows)


def top(table: Table, n: int, by: str | None = None,
        reverse: bool = True) -> Table:
    """取前 N 行。

    给了 ``by`` 就先按该列排序（默认降序）再取；否则按表格当前顺序切片。
    """
    st = sort_table(table, by, reverse=reverse) if by else table
    return Table(columns=st.columns, rows=st.rows[:max(0, n)])


# ---------- 渲染 ----------
def _markdown_cell(value) -> str:
    text = str(value).replace("\\", "\\\\").replace("|", "\\|")
    return text.replace("\r\n", "<br>").replace("\r", "<br>").replace("\n", "<br>")


def to_markdown(table: Table) -> str:
    if not table.columns or not table.rows:
        return ""
    lines = ["| " + " | ".join(_markdown_cell(c) for c in table.columns) + " |",
             "|" + "|".join(" --- " for _ in table.columns) + "|"]
    for row in table.rows:
        lines.append("| " + " | ".join(_markdown_cell(v) for v in row) + " |")
    return "\n".join(lines) + "\n"


def to_csv_text(table: Table) -> str:
    import io
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(table.columns)
    writer.writerows(table.rows)
    return buf.getvalue()


def _display_width(text: str) -> int:
    """终端显示宽度：CJK 全角字符算 2 列。"""
    width = 0
    for ch in text:
        width += 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
    return width


def to_text(table: Table) -> str:
    """对齐的纯文本表格（CJK 宽度对齐）。"""
    if not table.columns or not table.rows:
        return ""
    matrix = [[str(c) for c in table.columns]] + [
        [str(v) for v in row] for row in table.rows
    ]
    widths = [max(_display_width(row[i]) for row in matrix)
              for i in range(len(table.columns))]

    def fmt(row):
        cells = [cell + " " * (widths[i] - _display_width(cell))
                 for i, cell in enumerate(row)]
        return "| " + " | ".join(cells) + " |"

    lines = [fmt(matrix[0]),
             "|-" + "-|-".join("-" * w for w in widths) + "-|"]
    lines.extend(fmt(row) for row in matrix[1:])
    return "\n".join(lines) + "\n"

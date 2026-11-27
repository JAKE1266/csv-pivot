"""命令行入口：

    python -m csv_pivot samples/sales.csv --group region --agg amount:sum
    python -m csv_pivot samples/sales.csv -g region -a amount:sum:total -a order:count -s total
    python -m csv_pivot samples/sales.csv -g region -a amount:sum --where status:done --format md
    cat sales.csv | python -m csv_pivot - -g region -a amount:sum --top 3
"""
from __future__ import annotations

import argparse
import sys

from . import __version__
from .core import (
    Agg,
    PivotError,
    pivot,
    read_rows,
    sort_table,
    to_csv_text,
    to_markdown,
    to_text,
    top,
)


def _configure_standard_streams() -> None:
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            errors = "strict" if stream is sys.stdin else "replace"
            reconfigure(encoding="utf-8", errors=errors)


def _read_source(path: str):
    if path == "-":
        import csv
        import io
        return list(csv.DictReader(io.StringIO(sys.stdin.read())))
    return read_rows(path)


def main(argv=None) -> int:
    _configure_standard_streams()
    ap = argparse.ArgumentParser(
        prog="csv-pivot",
        description="零依赖 CSV 分组透视：group by → 聚合 → 排序 → 渲染",
    )
    ap.add_argument("--version", action="version", version=f"csv-pivot {__version__}")
    ap.add_argument("file", help="CSV 文件；'-' 表示 stdin")
    ap.add_argument("-g", "--group", action="append", default=[], metavar="列",
                    help="分组列，可多次指定（至少 1 个）")
    ap.add_argument("-a", "--agg", action="append", default=[], metavar="列:函数[:输出名]",
                    help="聚合定义，可多次指定，如 amount:sum:total")
    ap.add_argument("--where", action="append", default=[], metavar="列:值",
                    help="精确匹配过滤，可多次指定（多列同时约束）")
    ap.add_argument("-s", "--sort", metavar="列", help="按输出列排序")
    ap.add_argument("--desc", action="store_true", help="降序（配合 --sort）")
    ap.add_argument("--top", type=int, metavar="N", help="取排序后前 N 行（默认降序）")
    ap.add_argument("-f", "--format", choices=("text", "md", "csv"), default="text",
                    help="输出格式：text（默认）/ md / csv")
    args = ap.parse_args(argv)

    try:
        aggs = [Agg.parse(spec) for spec in args.agg]
        where = {}
        for spec in args.where:
            parts = spec.split(":", 1)
            if len(parts) != 2:
                raise PivotError(f"--where 写法应为 列:值: {spec!r}")
            where[parts[0]] = parts[1]
        rows = _read_source(args.file)
        table = pivot(rows, args.group, aggs, where or None)
        if args.top is not None and not args.sort:
            # 未显式排序时，--top 按最后一列降序取前 N
            table = top(table, args.top, table.columns[-1], reverse=True)
        elif args.sort:
            table = sort_table(table, args.sort, reverse=args.desc)
        if args.top is not None and args.sort:
            # 已显式排序：直接按当前顺序取前 N
            table = top(table, args.top)
    except PivotError as e:
        print(f"错误：{e}", file=sys.stderr)
        return 1
    except UnicodeError as e:
        print(f"错误：输入不是有效的 UTF-8：{e}", file=sys.stderr)
        return 1
    except OSError as e:
        print(f"错误：{e}", file=sys.stderr)
        return 1

    render = {"text": to_text, "md": to_markdown, "csv": to_csv_text}[args.format]
    sys.stdout.write(render(table))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

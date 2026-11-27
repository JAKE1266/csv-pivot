import tempfile
import unittest
from pathlib import Path

from csv_pivot import (
    Agg, PivotError, Table, pivot, read_rows, sort_table, to_csv_text,
    to_markdown, to_text, top,
)

ROWS = [
    {"region": "华东", "product": "键盘", "amount": "120", "status": "done"},
    {"region": "华东", "product": "鼠标", "amount": "80", "status": "done"},
    {"region": "华北", "product": "键盘", "amount": "200", "status": "pending"},
    {"region": "华南", "product": "鼠标", "amount": "60", "status": "done"},
]


class TestAgg(unittest.TestCase):
    def test_default_func(self):
        a = Agg.parse("product")
        self.assertEqual((a.column, a.func, a.output), ("product", "count", "product_count"))

    def test_two_parts(self):
        a = Agg.parse("amount:sum")
        self.assertEqual((a.column, a.func, a.output), ("amount", "sum", "amount_sum"))

    def test_three_parts(self):
        a = Agg.parse("amount:avg:均价")
        self.assertEqual((a.column, a.func, a.output), ("amount", "avg", "均价"))

    def test_bad_func(self):
        with self.assertRaises(PivotError):
            Agg.parse("amount:median")

    def test_bad_spec(self):
        with self.assertRaises(PivotError):
            Agg.parse("a:b:c:d")


class TestReadRows(unittest.TestCase):
    def test_read_and_bom(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bom.csv"
            p.write_text("\ufeffregion,amount\n华东,120\n", encoding="utf-8")
            rows = read_rows(p)
        self.assertEqual(rows, [{"region": "华东", "amount": "120"}])

    def test_missing_file(self):
        with self.assertRaises(PivotError):
            read_rows("nope.csv")


class TestPivot(unittest.TestCase):
    def test_count(self):
        t = pivot(ROWS, ["region"], [Agg.parse("product:count")])
        self.assertEqual(t.columns, ["region", "product_count"])
        self.assertEqual([r[0] for r in t.rows], ["华东", "华北", "华南"])
        self.assertEqual([r[1] for r in t.rows], [2, 1, 1])

    def test_sum(self):
        t = pivot(ROWS, ["region"], [Agg.parse("amount:sum:total")])
        self.assertEqual(t.columns, ["region", "total"])
        self.assertEqual(dict((r[0], r[1]) for r in t.rows),
                         {"华东": 200, "华北": 200, "华南": 60})

    def test_avg(self):
        t = pivot(ROWS, ["region"], [Agg.parse("amount:avg")])
        self.assertEqual(dict((r[0], r[1]) for r in t.rows),
                         {"华东": 100, "华北": 200, "华南": 60})

    def test_min_max(self):
        t = pivot(ROWS, ["region"], [Agg.parse("amount:min"), Agg.parse("amount:max")])
        self.assertEqual({r[0]: (r[1], r[2]) for r in t.rows},
                         {"华东": (80, 120), "华北": (200, 200), "华南": (60, 60)})

    def test_first_last(self):
        t = pivot(ROWS, ["region"], [Agg.parse("product:first"), Agg.parse("product:last")])
        self.assertEqual({r[0]: (r[1], r[2]) for r in t.rows},
                         {"华东": ("键盘", "鼠标"), "华北": ("键盘", "键盘"), "华南": ("鼠标", "鼠标")})

    def test_uniq(self):
        t = pivot(ROWS, ["region"], [Agg.parse("product:uniq")])
        self.assertEqual([r[1] for r in t.rows], [2, 1, 1])

    def test_multi_group(self):
        t = pivot(ROWS, ["region", "product"], [Agg.parse("amount:sum")])
        self.assertEqual(t.columns, ["region", "product", "amount_sum"])
        self.assertIn(["华东", "键盘", 120], t.rows)

    def test_where(self):
        t = pivot(ROWS, ["region"], [Agg.parse("amount:sum")], where={"status": "done"})
        self.assertEqual(dict((r[0], r[1]) for r in t.rows),
                         {"华东": 200, "华南": 60})

    def test_where_multi(self):
        t = pivot(ROWS, ["region"], [Agg.parse("amount:sum")],
                  where={"status": "done", "product": "鼠标"})
        self.assertEqual([r[0] for r in t.rows], ["华东", "华南"])

    def test_missing_column(self):
        with self.assertRaises(PivotError):
            pivot(ROWS, ["region"], [Agg.parse("nope:sum")])

    def test_no_group(self):
        with self.assertRaises(PivotError):
            pivot(ROWS, [], [Agg.parse("amount:sum")])

    def test_no_agg(self):
        with self.assertRaises(PivotError):
            pivot(ROWS, ["region"], [])

    def test_bad_number_row_no(self):
        bad = ROWS + [{"region": "华北", "product": "x", "amount": "abc", "status": "done"}]
        with self.assertRaises(PivotError) as ctx:
            pivot(bad, ["region"], [Agg.parse("amount:sum")])
        self.assertIn("第 6 行", str(ctx.exception))  # 数据第 5 条 + 表头
        self.assertIn("amount", str(ctx.exception))

    def test_empty_values_sum_zero(self):
        rows = [
            {"region": "华东", "amount": ""},
            {"region": "华东", "amount": ""},
        ]
        t = pivot(rows, ["region"], [Agg.parse("amount:sum")])
        self.assertEqual(t.rows[0][1], "")

    def test_empty_rows(self):
        t = pivot([], ["region"], [Agg.parse("amount:sum")])
        self.assertEqual(t.columns, ["region", "amount_sum"])
        self.assertEqual(t.rows, [])


class TestSortTop(unittest.TestCase):
    def make_table(self):
        return pivot(ROWS, ["region"], [Agg.parse("amount:sum:total")])

    def test_sort_asc_numeric(self):
        t = sort_table(self.make_table(), "total")
        self.assertEqual([r[0] for r in t.rows], ["华南", "华东", "华北"])

    def test_sort_desc_numeric(self):
        t = sort_table(self.make_table(), "total", reverse=True)
        self.assertEqual([r[0] for r in t.rows], ["华东", "华北", "华南"])

    def test_sort_string(self):
        t = sort_table(self.make_table(), "region")
        self.assertEqual([r[0] for r in t.rows], ["华东", "华北", "华南"])

    def test_sort_bad_column(self):
        with self.assertRaises(PivotError):
            sort_table(self.make_table(), "nope")

    def test_top(self):
        t = top(self.make_table(), 2, "total")
        self.assertEqual(len(t.rows), 2)
        self.assertEqual(t.rows[0][0], "华东")

    def test_top_keeps_order(self):
        t = top(self.make_table(), 2)  # 无 by：保持当前顺序
        self.assertEqual([r[0] for r in t.rows], ["华东", "华北"])


class TestRender(unittest.TestCase):
    def table(self):
        return pivot(ROWS, ["region"], [Agg.parse("amount:sum:total")])

    def test_text_alignment(self):
        out = to_text(self.table())
        self.assertIn("| region | total |", out)
        self.assertIn("| 华东   | 200   |", out)

    def test_markdown(self):
        out = to_markdown(self.table())
        lines = out.splitlines()
        self.assertEqual(lines[0], "| region | total |")
        self.assertIn("---", lines[1])

    def test_markdown_escapes_headers_and_cells(self):
        table = Table(["group|name", "value|total"], [["A|B", "C\\|D"]])
        self.assertEqual(
            to_markdown(table),
            "| group\\|name | value\\|total |\n"
            "| --- | --- |\n"
            "| A\\|B | C\\\\\\|D |\n",
        )

    def test_markdown_converts_all_newlines_to_breaks(self):
        table = Table(["key", "value"], [
            ["line1\nline2", "both\r\nlines"],
            ["carriage\rreturn", "trailing"],
        ])
        out = to_markdown(table)
        self.assertIn("| line1<br>line2 | both<br>lines |", out)
        self.assertIn("| carriage<br>return | trailing |", out)
        self.assertNotIn("\r", out)
        self.assertEqual(len(out.splitlines()), 4)

    def test_markdown_does_not_change_other_formats(self):
        table = Table(["group|name", "value|total"], [["A|B", "line1\nline2"]])
        self.assertIn("group|name,value|total", to_csv_text(table))
        self.assertIn('A|B,"line1\nline2"', to_csv_text(table))
        self.assertIn("| A|B", to_text(table))
        self.assertNotIn("\\|", to_text(table))

    def test_csv(self):
        out = to_csv_text(self.table())
        self.assertEqual(out.splitlines()[0], "region,total")

    def test_empty(self):
        self.assertEqual(to_text(pivot([], ["region"], [Agg.parse("amount:sum")])), "")


if __name__ == "__main__":
    unittest.main()

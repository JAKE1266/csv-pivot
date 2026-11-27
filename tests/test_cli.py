import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
SAMPLE = ROOT / "samples" / "sales.csv"
ENV = {**os.environ, "PYTHONIOENCODING": "utf-8"}  # Windows 子进程强制 UTF-8


def run_cli(*args, stdin_text=None, expect=0):
    r = subprocess.run([PY, "-m", "csv_pivot", *args], input=stdin_text,
                       capture_output=True, text=True, encoding="utf-8",
                       env=ENV, cwd=ROOT)
    if r.returncode != expect:
        raise AssertionError(f"exit={r.returncode} (expect {expect})\n"
                             f"stdout={r.stdout}\nstderr={r.stderr}")
    return r


class TestCli(unittest.TestCase):
    def test_basic_sum(self):
        r = run_cli(str(SAMPLE), "-g", "region", "-a", "amount:sum:total")
        self.assertIn("| region | total |", r.stdout)
        self.assertIn("| 华东   | 2400  |", r.stdout)

    def test_count_and_multi_agg(self):
        r = run_cli(str(SAMPLE), "-g", "region", "-a", "order:count:n",
                    "-a", "amount:sum:total")
        self.assertIn("| region | n | total |", r.stdout)
        self.assertIn("华东   | 3 | 2400  |", r.stdout)

    def test_where(self):
        r = run_cli(str(SAMPLE), "-g", "region", "-a", "amount:sum",
                    "--where", "status:done")
        self.assertIn("| 华北   | 1500", r.stdout)  # 仅 A004 done
        self.assertIn("| 华东   | 2400", r.stdout)  # A001+A002+A007

    def test_sort_desc(self):
        r = run_cli(str(SAMPLE), "-g", "region", "-a", "amount:sum:total",
                    "-s", "total", "--desc")
        lines = [l for l in r.stdout.splitlines() if l.startswith("|")][2:]
        self.assertTrue(lines[0].lstrip("| ").startswith("华东"))

    def test_top(self):
        r = run_cli(str(SAMPLE), "-g", "region", "-a", "amount:sum:total",
                    "--top", "2", "-s", "total")
        lines = [l for l in r.stdout.splitlines() if l.startswith("|")][2:]
        self.assertEqual(len(lines), 2)

    def test_format_md(self):
        r = run_cli(str(SAMPLE), "-g", "region", "-a", "amount:sum", "-f", "md")
        self.assertEqual(r.stdout.splitlines()[0], "| region | amount_sum |")

    def test_format_csv(self):
        r = run_cli(str(SAMPLE), "-g", "region", "-a", "amount:sum", "-f", "csv")
        self.assertEqual(r.stdout.splitlines()[0], "region,amount_sum")

    def test_stdin(self):
        data = "region,amount\n华东,10\n华东,20\n"
        r = run_cli("-", "-g", "region", "-a", "amount:sum", stdin_text=data)
        self.assertIn("| 华东   | 30", r.stdout)

    def test_no_group(self):
        r = run_cli(str(SAMPLE), "-a", "amount:sum", expect=1)
        self.assertIn("至少需要一个分组列", r.stderr)

    def test_no_agg(self):
        r = run_cli(str(SAMPLE), "-g", "region", expect=1)
        self.assertIn("至少需要一个聚合", r.stderr)

    def test_bad_agg(self):
        r = run_cli(str(SAMPLE), "-g", "region", "-a", "amount:median", expect=1)
        self.assertIn("未知聚合函数", r.stderr)

    def test_bad_number(self):
        r = run_cli("-", "-g", "region", "-a", "amount:sum",
                    stdin_text="region,amount\n华东,abc\n", expect=1)
        self.assertIn("无法解析为数字", r.stderr)

    def test_missing_file(self):
        r = run_cli("nope.csv", "-g", "region", "-a", "amount:sum", expect=1)
        self.assertIn("文件不存在", r.stderr)


if __name__ == "__main__":
    unittest.main()

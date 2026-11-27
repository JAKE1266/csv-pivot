import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
SAMPLE = ROOT / "samples" / "sales.csv"


def run_cli(*args, stdin_text=None, expect=0):
    r = subprocess.run([PY, "-m", "csv_pivot", *args], input=stdin_text,
                       capture_output=True, text=True, encoding="utf-8")
    if r.returncode != expect:
        raise AssertionError(f"exit={r.returncode} (expect {expect})\n"
                             f"stdout={r.stdout}\nstderr={r.stderr}")
    return r


def run_cli_bytes(*args, stdin_data=b"", expect=0):
    env = {**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"}
    r = subprocess.run([PY, "-m", "csv_pivot", *args], input=stdin_data,
                       capture_output=True, env=env)
    if r.returncode != expect:
        raise AssertionError(f"exit={r.returncode} (expect {expect})\n"
                             f"stdout={r.stdout!r}\nstderr={r.stderr!r}")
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

    def test_markdown_escapes_headers_and_cells(self):
        r = run_cli("-", "-g", "group|name", "-a", "amount:sum:value|total",
                    "-f", "md", stdin_text="group|name,amount\nA|B,10\n")
        self.assertEqual(
            r.stdout,
            "| group\\|name | value\\|total |\n"
            "| --- | --- |\n"
            "| A\\|B | 10 |\n",
        )

    def test_format_csv(self):
        r = run_cli(str(SAMPLE), "-g", "region", "-a", "amount:sum", "-f", "csv")
        self.assertEqual(r.stdout.splitlines()[0], "region,amount_sum")

    def test_stdin(self):
        data = "region,amount\n华东,10\n华东,20\n"
        r = run_cli("-", "-g", "region", "-a", "amount:sum", stdin_text=data)
        self.assertIn("| 华东   | 30", r.stdout)

    def test_utf8_bytes_pipe_and_error_under_legacy_encoding(self):
        data = "region,amount\n华东,10\n华东,20\n".encode("utf-8")
        r = run_cli_bytes("-", "-g", "region", "-a", "amount:sum", stdin_data=data)
        self.assertIn("| 华东   | 30", r.stdout.decode("utf-8"))

        bad = "region,amount\n华东,abc\n".encode("utf-8")
        r = run_cli_bytes("-", "-g", "region", "-a", "amount:sum",
                          stdin_data=bad, expect=1)
        self.assertIn("无法解析为数字", r.stderr.decode("utf-8"))

    def test_invalid_utf8_stdin_fails_without_replacement(self):
        r = run_cli_bytes("-", "-g", "region", "-a", "amount:sum",
                          stdin_data=b"region,amount\n\xff,10\n", expect=1)
        self.assertEqual(r.stdout, b"")
        self.assertIn("UTF-8", r.stderr.decode("utf-8"))
        self.assertNotIn("\ufffd", r.stderr.decode("utf-8"))

    def test_version(self):
        r = run_cli("--version")
        self.assertEqual(r.stdout.strip(), "csv-pivot 0.1.1")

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

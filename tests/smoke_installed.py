import csv
import io
import os
import subprocess
import sys
import sysconfig
import tempfile
from importlib import metadata
from pathlib import Path

import csv_pivot


def main() -> None:
    dist = metadata.distribution("csv-pivot")
    assert dist.metadata["Name"] == "csv-pivot"
    assert dist.version == "0.1.1"
    assert csv_pivot.__version__ == "0.1.1"
    assert dist.metadata["Requires-Python"] == ">=3.8"

    source_root = Path(__file__).resolve().parent.parent
    module_path = Path(csv_pivot.__file__).resolve()
    assert source_root not in module_path.parents, module_path

    executable = Path(sysconfig.get_path("scripts")) / (
        "csv-pivot.exe" if os.name == "nt" else "csv-pivot"
    )
    assert executable.is_file(), executable

    version = subprocess.run(
        [str(executable), "--version"], capture_output=True, check=True
    )
    assert version.stdout.strip() == b"csv-pivot 0.1.1"

    buf = io.StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(["region", "product", "amount"])
    writer.writerow(["华东", "A|B", "10"])
    writer.writerow(["华东", "C\\D\nnext", "20"])
    data = buf.getvalue().encode("utf-8")

    env = {**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"}
    with tempfile.TemporaryDirectory() as workdir:
        result = subprocess.run(
            [sys.executable, "-m", "csv_pivot", "-", "-g", "region",
             "-a", "product:first", "-a", "amount:sum:total", "-f", "md"],
            input=data, capture_output=True, cwd=workdir, env=env, check=True,
        )
        output = result.stdout.decode("utf-8")
        assert "| region | product_first | total |" in output
        assert "| 华东 | A\\|B | 30 |" in output

        bad = subprocess.run(
            [sys.executable, "-m", "csv_pivot", "-", "-g", "region",
             "-a", "amount:sum"],
            input="region,amount\n华东,abc\n".encode("utf-8"),
            capture_output=True, cwd=workdir, env=env,
        )
        assert bad.returncode == 1
        assert "无法解析为数字" in bad.stderr.decode("utf-8")

        invalid = subprocess.run(
            [sys.executable, "-m", "csv_pivot", "-", "-g", "region",
             "-a", "amount:sum"],
            input=b"region,amount\n\xff,10\n",
            capture_output=True, cwd=workdir, env=env,
        )
        assert invalid.returncode == 1
        assert invalid.stdout == b""
        assert "UTF-8" in invalid.stderr.decode("utf-8")

    print("installed csv-pivot 0.1.1 smoke: OK")


if __name__ == "__main__":
    main()

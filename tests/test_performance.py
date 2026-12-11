import subprocess
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_mini_benchmark_has_no_concurrency_errors():
    script = PROJECT_ROOT / "backend" / "scripts" / "benchmark_predict.py"
    result = subprocess.run(
        [
            sys.executable,
            str(script),
            "--mode",
            "in-process",
            "--requests",
            "60",
            "--concurrency",
            "4",
            "--p95-target-ms",
            "5000",
        ],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        timeout=120,
    )

    assert result.returncode == 0, result.stderr

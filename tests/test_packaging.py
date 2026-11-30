import subprocess
import sys
from pathlib import Path


def test_wheel_builds_without_duplicate_vendor_init(tmp_path: Path):
  subprocess.run(
    [sys.executable, "-m", "pip", "install", "build"],
    capture_output=True,
    check=True,
  )
  wheel_dir = tmp_path / "wheels"
  wheel_dir.mkdir()
  subprocess.run(
    [sys.executable, "-m", "build", "--wheel", "-o", str(wheel_dir)],
    cwd=Path(__file__).resolve().parents[1],
    check=True,
    capture_output=True,
  )
  assert list(wheel_dir.glob("*.whl"))
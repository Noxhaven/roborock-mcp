import subprocess
import sys
import zipfile
from collections import Counter
from pathlib import Path


def test_wheel_builds_without_duplicate_entries(tmp_path: Path):
    wheel_dir = tmp_path / "wheels"
    wheel_dir.mkdir()
    result = subprocess.run(
        [sys.executable, "-m", "build", "--wheel", "--no-isolation", "-o", str(wheel_dir)],
        cwd=Path(__file__).resolve().parents[1],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, f"wheel build failed:\n{result.stdout}\n{result.stderr}"
    wheels = list(wheel_dir.glob("*.whl"))
    assert len(wheels) == 1
    with zipfile.ZipFile(wheels[0]) as archive:
        counts = Counter(archive.namelist())
    duplicates = {name: count for name, count in counts.items() if count > 1}
    assert not duplicates, f"Duplicate entries found in wheel: {duplicates}"
    assert counts["eufy_mcp/vendor/__init__.py"] == 1
    assert counts["eufy_mcp/vendor/robovac_mqtt/api/commands.py"] == 1

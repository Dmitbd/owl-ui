"""Run all deterministic Lua 5.1 checks from any working directory."""
import subprocess
import sys
from pathlib import Path

directory = Path(__file__).resolve().parent
for script in ("addon_layout_test.py", "nameplate_ui_test.py", "nameplate_auras_test.py",
               "nameplate_castbar_test.py", "nameplate_cast_tracking_test.py", "nameplate_players_test.py"):
    subprocess.run([sys.executable, str(directory / script)], cwd=directory.parent, check=True)
print("PASS: all 6 test scripts.")

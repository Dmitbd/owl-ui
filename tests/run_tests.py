"""Run all deterministic Lua 5.1 checks from any working directory."""
import subprocess
import sys
from pathlib import Path

directory = Path(__file__).resolve().parent
scripts = ("addon_layout_test.py", "font_metrics_test.py", "unit_frames_config_test.py", "native_bottom_test.py", "keybinding_ui_test.py", "player_castbar_test.py", "player_procs_test.py", "equipment_procs_test.py", "target_auras_test.py", "nameplate_ui_test.py",
           "target_castbar_test.py", "nameplate_auras_test.py", "nameplate_castbar_test.py",
           "nameplate_cast_tracking_test.py", "nameplate_players_test.py")
for script in scripts:
    subprocess.run([sys.executable, str(directory / script)], cwd=directory.parent, check=True)
print(f"PASS: all {len(scripts)} test scripts.")

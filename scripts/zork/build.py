"""Write worlds/zork whole: each episode with its own generator, in order.

    python scripts/zork/build.py [folder]
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent
WORLD = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parents[1] / "worlds" / "zork"
for game in ("z1", "z2", "z3"):
    subprocess.run([sys.executable, str(HERE / game / "build.py"), str(WORLD)], check=True)

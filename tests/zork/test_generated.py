"""The YAML of worlds/zork is what scripts/zork writes: it is not edited."""

import subprocess
import sys

from tests.zork.test_white_house import WORLD

BUILD = WORLD.parents[1] / "scripts" / "zork" / "z1" / "build.py"


def files(folder):
    return {str(f.relative_to(folder)): f.read_text(encoding="utf-8")
            for f in sorted(folder.rglob("*")) if f.is_file()}


def test_the_world_is_what_its_generator_writes(tmp_path):
    subprocess.run([sys.executable, str(BUILD), str(tmp_path / "zork")], check=True)
    written = files(tmp_path / "zork")
    assert written.keys() == files(WORLD).keys()
    for name, text in files(WORLD).items():
        assert written[name] == text, name

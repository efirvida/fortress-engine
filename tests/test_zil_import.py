"""The reader of the original data (scripts/import_zil.py)."""

import importlib.util
from pathlib import Path

_path = Path(__file__).parent.parent / "scripts" / "import_zil.py"
_spec = importlib.util.spec_from_file_location("import_zil", _path)
zil = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(zil)

SOURCE = r'''"SUBTITLE A HUT"
<GLOBAL KEY-FLAG <>>
<ROOM HUT
      (IN ROOMS)
      (LDESC
"A \"small\" hut,
by the sea.|
It creaks.")
      (NORTH TO BEACH)
      (SOUTH "Only rocks.")
      (UP TO ROOF IF KEY-FLAG ELSE "Too high.")
      (IN TO SHED IF DOOR IS OPEN)
      (DOWN PER HOLE-F) ;"to CAVE"
      ;(WEST TO NOWHERE)
      (FLAGS RLANDBIT ONBIT)>
;<OBJECT GHOST (IN HUT)>
<OBJECT LAMP
	(IN HUT)
	(SYNONYM LAMP LIGHT)
	(ADJECTIVE OLD)
	(DESC "old lamp")
	(SIZE 5)
	(VALUE 1 2)>
'''


def test_places_and_things():
    assert zil.things(SOURCE) == {
        "HUT": {
            "kind": "ROOM", "IN": "ROOMS",
            "LDESC": 'A "small" hut, by the sea.\nIt creaks.',
            "FLAGS": ["RLANDBIT", "ONBIT"],
            "exits": {
                "NORTH": {"to": "BEACH"},
                "SOUTH": {"else": "Only rocks."},
                "UP": {"to": "ROOF", "if": "KEY-FLAG", "else": "Too high."},
                "IN": {"to": "SHED", "open": "DOOR"},
                "DOWN": {"by": "HOLE-F"},
            },
        },
        "LAMP": {
            "kind": "OBJECT", "exits": {}, "IN": "HUT",
            "SYNONYM": ["LAMP", "LIGHT"], "ADJECTIVE": ["OLD"],
            "DESC": "old lamp", "SIZE": "5", "VALUE": ["1", "2"],
        },
    }

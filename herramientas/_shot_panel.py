import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); sys.path.insert(0, str(Path(__file__).parent.parent / "tests"))
import panel as P
from test_contactos import CONTACTOS
P.traer_contactos = lambda *a, **k: [P._contacto(x) for x in CONTACTOS]
exec(open(Path(__file__).parent / "panel_admin.py", encoding="utf-8").read(), {"__file__": str(Path(__file__).parent / "panel_admin.py"), "__name__": "__main__"})

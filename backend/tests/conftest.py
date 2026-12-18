import os
import sys
import tempfile
from pathlib import Path

# Antes de importar logos: DATA_DIR y ajustes en una carpeta temporal (app.py marca/borra cosas al importar)
_TMP = Path(tempfile.mkdtemp(prefix="logos-tests-"))
os.environ["LOGOS_DATA_DIR"] = str(_TMP / "data")
os.environ["LOGOS_SETTINGS"] = str(_TMP / "settings.local.json")
(_TMP / "data").mkdir()

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

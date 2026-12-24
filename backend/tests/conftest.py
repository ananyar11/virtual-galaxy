import os
import sys
import tempfile
from pathlib import Path

_tmp = tempfile.mkdtemp(prefix="cg-test-")
os.environ["CG_DATABASE_URL"] = f"sqlite:///{Path(_tmp, 'test.db').as_posix()}"
os.environ["CG_STORAGE_DIR"] = str(Path(_tmp, "storage"))
os.environ["CG_DETECTOR"] = "hog"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

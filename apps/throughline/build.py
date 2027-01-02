"""Package the app as one file that runs on any computer with Python: dist/throughline.pyz"""
import zipapp
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TARGET = ROOT / "dist" / "throughline.pyz"


def wanted(path: Path) -> bool:
    return path.parts[0] in ("throughline", "__main__.py") and "__pycache__" not in path.parts


if __name__ == "__main__":
    TARGET.parent.mkdir(exist_ok=True)
    zipapp.create_archive(ROOT, TARGET, interpreter="/usr/bin/env python3", filter=wanted, compressed=True)
    print(TARGET)

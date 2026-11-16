import sys
from pathlib import Path

# Make the backend package (backend/app) importable as `app` from the repository root.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))

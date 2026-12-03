"""Launch the FastAPI web frontend (`python -m recsys` or `python app.py`)."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import main  # noqa: E402


if __name__ == "__main__":
    main()

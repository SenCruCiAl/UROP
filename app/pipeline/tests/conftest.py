import sys
from pathlib import Path

# The packager scripts are run directly (python packager/build_package.py), so they import `common` as a sibling.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packager"))

"""PyInstaller entry script for zamex Desktop (see zamex_desktop.spec).

zamex.app.main.main() calls multiprocessing.freeze_support() first, so
scikit-learn/joblib worker processes started by the frozen app work.
"""

import sys

from zamex.app.main import main

if __name__ == "__main__":
    sys.exit(main())

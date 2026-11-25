"""Paper-instance evaluation: score every method on the canonical Svalbard instance.

Runs the train-slice evaluator restricted to the paper's deterministic 10-order
instance and writes scoring/scores.json. It runs methods through the same
``scripts/explain_<name>.sh`` interface and never imports method/.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

if __name__ == "__main__":
    args = sys.argv[1:] or ["--output", "/home/user/scoring/scores.json"]
    sys.exit(subprocess.call([sys.executable, str(HERE / "train" / "evaluate.py"),
                              "--only", "canonical_svalbard", *args]))

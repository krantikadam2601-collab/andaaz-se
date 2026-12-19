"""Allow running the pipeline with `python -m ai_pipeline` without warnings."""

import sys

from .pipeline import main

if __name__ == "__main__":
    sys.exit(main())

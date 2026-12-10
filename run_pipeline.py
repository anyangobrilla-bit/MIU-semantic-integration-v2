"""Run the whole integration pipeline from source data to query results.

    python run_pipeline.py

Each step can also be run on its own from the src folder, for example
python src/run_queries.py. Console output is copied to output/run_log.txt.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

import apply_mappings  # noqa: E402
import create_sources  # noqa: E402
import lift_sources  # noqa: E402
import match_entities  # noqa: E402
import reason  # noqa: E402
import run_queries  # noqa: E402
import validate  # noqa: E402
from common import OUTPUT_DIR  # noqa: E402


class Tee:
    """Write console output to the screen and to a log file."""

    def __init__(self, *streams):
        self.streams = streams

    def write(self, text):
        for s in self.streams:
            s.write(text)

    def flush(self):
        for s in self.streams:
            s.flush()


def main() -> int:
    OUTPUT_DIR.mkdir(exist_ok=True)
    with open(OUTPUT_DIR / "run_log.txt", "w", encoding="utf-8") as log:
        sys.stdout = Tee(sys.__stdout__, log)
        try:
            print("MIU semantic integration pipeline")
            print("=" * 33)
            create_sources.main()
            match_entities.main()
            raw = lift_sources.main()
            integrated = apply_mappings.main(raw)
            inferred = reason.main(integrated)
            ok = validate.main(integrated, inferred)
            run_queries.main(integrated, inferred)
            print()
            print("Pipeline finished:", "all checks passed" if ok else "SOME CHECKS FAILED")
            return 0 if ok else 1
        finally:
            sys.stdout = sys.__stdout__


if __name__ == "__main__":
    sys.exit(main())

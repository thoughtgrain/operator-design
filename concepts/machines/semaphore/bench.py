"""The knobs for semaphore: frame(values, notes) draws any position, for the bench and opxy/tools/sweep.py."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from concepts.build import draw, specs  # noqa: E402

SPEC = specs()[0]["semaphore"]


def frame(values: dict[str, float], notes: float) -> str:
    return draw(SPEC, values, notes)

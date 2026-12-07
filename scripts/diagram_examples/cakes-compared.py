"""Three same-size cakes in halves, quarters and eighths, one part pink on each."""

from clay import Picture
from diagram_shapes import cakes

ASKS = (
    "Three same-size round cakes in 2, 4 and 8 equal parts, one pink part each: which is biggest?"
)
YEAR = "P3"
ANSWER = "1/2"


def draw() -> Picture:
    return cakes(("round", 2, 1), ("round", 4, 1), ("round", 8, 1))

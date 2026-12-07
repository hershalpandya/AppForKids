"""A regular polygon whose sides the child counts."""

from clay import Picture
from diagram_shapes import polygon

ASKS = "A regular hexagon: how many sides does it have?"
YEAR = "P2"
ANSWER = "6"


def draw() -> Picture:
    picture = Picture(720)
    polygon(picture, "hexagon", 360, 360, 290, sides=6, turn=30)
    return picture

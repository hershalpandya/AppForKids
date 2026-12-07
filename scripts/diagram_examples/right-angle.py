"""An angle to compare with a right angle."""

from clay import Picture
from diagram_shapes import angle

ASKS = "Two rods meeting at a right angle, its corner marked with a square."
YEAR = "P4"


def draw() -> Picture:
    return angle(90, turn=10)

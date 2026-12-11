"""Petits Pas multiplication series: 6 plates with 2 chocolates on each, the last one just added."""

from clay import Picture
from diagram_shapes import plates, plates_width

ASKS = "6 plates with 2 chocolates on each: how many plates, how many on each, how many in all?"
YEAR = "P1"
ANSWER = "12"


def draw() -> Picture:
    picture = Picture(plates_width(6))
    plates(picture, "plates", 6, 2, new=1)
    return picture

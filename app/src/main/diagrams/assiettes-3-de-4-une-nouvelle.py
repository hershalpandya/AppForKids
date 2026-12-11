"""Petits Pas multiplication series: 3 plates with 4 chocolates on each, the last one just added."""

from clay import Picture
from diagram_shapes import plates, plates_width

ASKS = "3 plates with 4 chocolates on each: how many plates, how many on each, how many in all?"
YEAR = "P1"
ANSWER = "12"


def draw() -> Picture:
    picture = Picture(plates_width(3))
    plates(picture, "plates", 3, 4, new=1)
    return picture

"""Petits Pas multiplication series: 2 plates with 2 chocolates on each, the last one just added."""

from clay import Picture
from diagram_shapes import plates, plates_width

ASKS = "2 plates with 2 chocolates on each: how many plates, how many on each, how many in all?"
YEAR = "P1"
ANSWER = "4"


def draw() -> Picture:
    picture = Picture(plates_width(2))
    plates(picture, "plates", 2, 2, new=1)
    return picture

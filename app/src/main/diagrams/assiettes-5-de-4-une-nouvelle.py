"""Petits Pas multiplication series: 5 plates with 4 chocolates on each, the last one just added."""

from clay import Picture
from diagram_shapes import plates, plates_width

ASKS = "5 plates with 4 chocolates on each: how many plates, how many on each, how many in all?"
YEAR = "P1"
ANSWER = "20"


def draw() -> Picture:
    picture = Picture(plates_width(5))
    plates(picture, "plates", 5, 4, new=1)
    return picture

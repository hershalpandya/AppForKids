"""Petits Pas multiplication series: 4 plates with 9 chocolates on each."""

from clay import Picture
from diagram_shapes import plates, plates_width

ASKS = "4 plates with 9 chocolates on each: how many plates, how many on each, how many in all?"
YEAR = "P1"
ANSWER = "36"


def draw() -> Picture:
    picture = Picture(plates_width(4))
    plates(picture, "plates", 4, 9)
    return picture

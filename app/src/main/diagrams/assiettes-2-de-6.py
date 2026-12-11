"""Petits Pas multiplication series: 2 plates with 6 chocolates on each."""

from clay import Picture
from diagram_shapes import plates, plates_width

ASKS = "2 plates with 6 chocolates on each: how many plates, how many on each, how many in all?"
YEAR = "P1"
ANSWER = "12"


def draw() -> Picture:
    picture = Picture(plates_width(2))
    plates(picture, "plates", 2, 6)
    return picture

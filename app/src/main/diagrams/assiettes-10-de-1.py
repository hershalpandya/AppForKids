"""Petits Pas multiplication series: 10 plates with 1 chocolates on each."""

from clay import Picture
from diagram_shapes import plates, plates_width

ASKS = "10 plates with 1 chocolates on each: how many plates, how many on each, how many in all?"
YEAR = "P1"
ANSWER = "10"


def draw() -> Picture:
    picture = Picture(plates_width(10))
    plates(picture, "plates", 10, 1)
    return picture

"""Petits Pas multiplication series: 6 plates with 5 chocolates on each."""

from clay import Picture
from diagram_shapes import plates, plates_width

ASKS = "6 plates with 5 chocolates on each: how many plates, how many on each, how many in all?"
YEAR = "P1"
ANSWER = "30"


def draw() -> Picture:
    picture = Picture(plates_width(6))
    plates(picture, "plates", 6, 5)
    return picture

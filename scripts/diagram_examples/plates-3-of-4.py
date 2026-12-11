"""Equal groups for multiplication: plates with the same number of chocolates on each.

The helper sizes the picture for its plates and records how many plates there are and how many
chocolates sit on each one."""

from clay import Picture
from diagram_shapes import plates, plates_width

ASKS = "3 plates with 4 chocolates on each: how many chocolates are there in all?"
YEAR = "P2"
ANSWER = "12"


def draw() -> Picture:
    picture = Picture(plates_width(3))
    plates(picture, "plates", 3, 4)
    return picture

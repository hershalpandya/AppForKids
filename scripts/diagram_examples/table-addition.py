"""An addition table with one empty cell to fill."""

from clay import Picture
from diagram_shapes import table

ASKS = (
    "An addition table: + across the top 1, 2, 3; down the side 10, 20; the cell 20 + 3 is empty."
)
YEAR = "P2"
ANSWER = "23"


def draw() -> Picture:
    picture = Picture(760)
    cells = (("+", "1", "2", "3"), ("10", "11", "12", "13"), ("20", "21", "22", "?"))
    table(picture, 40, 200, cells, width=170, height=110)
    return picture

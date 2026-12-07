"""A bar chart to read: how many children have each pet."""

from clay import Picture
from diagram_shapes import bar_chart

ASKS = (
    "A bar chart with four bars of 3, 5, 2 and 4 on an axis from 0 to 6: how many children"
    " chose the most popular pet?"
)
YEAR = "P2"
ANSWER = "5"


def draw() -> Picture:
    picture = Picture(820)
    bar_chart(picture, 20, 660, values=(3, 5, 2, 4), top_value=6, step=1, height=560)
    return picture

"""Les fractions autour de moi, question 3: a quarter of an hour on a clock face."""

from clay import Picture
from diagram_shapes import clock

ASKS = (
    "A clock face cut into 4 equal quarters from 12, the quarter from 12 to 3 shaded, the minute"
    " hand on 3: a quarter of an hour is 1 of 4 equal parts of the hour."
)
YEAR = "P3"
ANSWER = "1/4"


def draw() -> Picture:
    picture = Picture(720)
    clock(picture, 360, 360, 320, hour=12, minute=15, shade=15)
    return picture

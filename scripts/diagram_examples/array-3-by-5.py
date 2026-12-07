"""An array of counters for multiplication, with a hand-drawn element of the program's own.

The frame is drawn directly with drawsvg in the clay look: it is decoration, so it records no
fact. The counters are a helper's, which records how many there are."""

import drawsvg as dw
from clay import Picture
from diagram_shapes import counters

ASKS = "3 rows of 5 counters: how many counters are there?"
YEAR = "P2"
ANSWER = "15"


def draw() -> Picture:
    picture = Picture(800)
    tray = dw.Group(filter=picture.clay(14, seed=4, grain=0.5))
    tray.append(dw.Rectangle(90, 170, 620, 380, rx=40, fill="#ffe3c2"))
    picture.add(tray)
    counters(picture, "counters", rows=3, columns=5, cx=400, cy=360)
    return picture

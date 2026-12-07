"""Tens and ones, question 1: 4 tens and 6 ones as base-ten blocks."""

from clay import Picture
from diagram_shapes import base_ten

ASKS = (
    "Base-ten blocks: 4 rods of ten cubes each and 6 loose cubes the same size, so a child can"
    " count 4 tens and 6 ones."
)
YEAR = "Class 2"
ANSWER = "46"


def draw() -> Picture:
    picture = Picture(640)
    base_ten(picture, 40, 680, tens=4, ones=6, size=56)
    return picture

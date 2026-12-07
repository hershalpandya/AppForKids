"""L'atelier des fractions, question 9: 4 quarters of a metre make how many half-metres?"""

from fractions import Fraction

from clay import Picture
from diagram_shapes import ruler

ASKS = (
    "A metre stick from 0 to 1 cut into 4 equal quarter bands in alternate colours, with a tick at"
    " every quarter and a longer one at the half: two quarters make each half-metre."
)
YEAR = "P3"
ANSWER = "2"


def draw() -> Picture:
    picture = Picture(1440)
    ruler(
        picture,
        90,
        1350,
        170,
        end=1,
        step=Fraction(1, 4),
        labels=(0, 1),
        bands=Fraction(1, 4),
        thickness=190,
    )
    return picture

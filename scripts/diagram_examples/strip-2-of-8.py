"""L'atelier des fractions, question 3: a strip of 8 equal cells, 2 of them dark."""

from clay import Picture
from diagram_shapes import strip

ASKS = "A strip of 8 equal square cells, the first 2 dark: which fraction in eighths is dark?"
YEAR = "P3"
ANSWER = "2/8"


def draw() -> Picture:
    picture = Picture(1120)
    strip(picture, 560, 360, cells=8, shaded=2, size=130)
    return picture

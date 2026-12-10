# attack.geometry - Reconstructed from attack.geometry.dis.txt (Pyarmor 015394, Python 3.10).
# Screen-space deploy edges of the (zoomed-out) enemy village diamond.
# Each side is ((x1, y1), (x2, y2)).

from core.fixed_points import (
    DEPLOY_FOUR_SIDES as FOUR_SIDES,
    DEPLOY_FOUR_SIDES_REVERSED as FOUR_SIDES_REVERSED,
)


# The 3-side set is the first three edges of FOUR_SIDES_REVERSED
# (bottom-right, top-right, top-left; bottom-left edge excluded).
THREE_SIDES = [FOUR_SIDES_REVERSED[0], FOUR_SIDES_REVERSED[1], FOUR_SIDES_REVERSED[2]]

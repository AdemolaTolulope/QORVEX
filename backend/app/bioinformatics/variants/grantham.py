"""Grantham physicochemical distance between amino acids.

Grantham, R. (1974). Amino acid difference formula to help explain protein
evolution. Science 185(4154), 862-864.

The distance combines differences in composition, polarity and molecular
volume:

``D = 50.723 * sqrt(alpha*(dc)^2 + beta*(dp)^2 + gamma*(dv)^2)``

with ``alpha = 1.833``, ``beta = 0.1018`` and ``gamma = 0.000399``. The factor
50.723 normalises the mean pairwise distance to 100.

The Grantham distance quantifies physicochemical dissimilarity. It is *not* a
measure of pathogenicity.
"""

from __future__ import annotations

import math

ALPHA = 1.833
BETA = 0.1018
GAMMA = 0.000399
SCALE = 50.723

#: composition (c), polarity (p) and molecular volume (v) from Grantham (1974)
GRANTHAM_PROPERTIES: dict[str, tuple[float, float, float]] = {
    "A": (0.00, 8.1, 31.0),
    "R": (0.65, 10.5, 124.0),
    "N": (1.33, 11.6, 56.0),
    "D": (1.38, 13.0, 54.0),
    "C": (2.75, 5.5, 55.0),
    "Q": (0.89, 10.5, 85.0),
    "E": (0.92, 12.3, 83.0),
    "G": (0.74, 9.0, 3.0),
    "H": (0.58, 10.4, 96.0),
    "I": (0.00, 5.2, 111.0),
    "L": (0.00, 4.9, 111.0),
    "K": (0.33, 11.3, 119.0),
    "M": (0.00, 5.7, 105.0),
    "F": (0.00, 5.2, 132.0),
    "P": (0.39, 8.0, 32.5),
    "S": (1.42, 9.2, 32.0),
    "T": (0.71, 8.6, 61.0),
    "W": (0.13, 5.4, 170.0),
    "Y": (0.20, 6.2, 136.0),
    "V": (0.00, 5.9, 84.0),
}


def grantham_distance(first: str, second: str) -> float | None:
    """Return the Grantham distance between two amino acids (None if undefined)."""
    first = first.upper()
    second = second.upper()
    if first not in GRANTHAM_PROPERTIES or second not in GRANTHAM_PROPERTIES:
        return None
    c1, p1, v1 = GRANTHAM_PROPERTIES[first]
    c2, p2, v2 = GRANTHAM_PROPERTIES[second]
    value = (
        ALPHA * (c1 - c2) ** 2 + BETA * (p1 - p2) ** 2 + GAMMA * (v1 - v2) ** 2
    )
    return SCALE * math.sqrt(value)


__all__ = ["GRANTHAM_PROPERTIES", "grantham_distance"]

"""screenbox — a virtual pixel display for learning graphics from pixels up."""

from screenbox._decode import read_image
from screenbox._screen import Screen

__all__ = ["Screen", "read_image"]
__version__ = "0.0.1"

"""Colours, metrics and timings. Points are logical (what a Mac calls points);
the viewer multiplies by the display scale to get physical pixels."""

from __future__ import annotations

# -- colour ---------------------------------------------------------------
# Chrome is allowed to be soft; the canvas never is.
WINDOW_BG = (0x0E, 0x0E, 0x10)
# The hatched backdrop behind the canvas, seen when the canvas is smaller than
# the window. One band is slightly lighter than the window; the other *is* it.
STRIPE_A = (0x14, 0x14, 0x1A)
STRIPE_B = WINDOW_BG
STRIPE_WIDTH = 10.0       # points per band
STRIPE_FADE = 8.0         # how fast the hatch appears as the canvas shrinks
CHROME_BG = (0x17, 0x17, 0x1A)
HAIRLINE = (0x2A, 0x2A, 0x2E)
LABEL = (0x7A, 0x7A, 0x82)
VALUE = (0xED, 0xED, 0xF0)
ACCENT = (0x4C, 0x9A, 0xFF)
ACCENT_HOT = (0x8F, 0xC1, 0xFF)
GRID = (0x3A, 0x3A, 0x42)
BLACK_PIXEL = (0x00, 0x00, 0x00)
WHITE_PIXEL = (0xFF, 0xFF, 0xFF)

# -- metrics (points) -----------------------------------------------------
STATUS_BAR_HEIGHT = 30.0
PADDING = 12.0
FONT_SIZE = 13.0
FIELD_GAP = 6.0
GROUP_GAP = 18.0
SWATCH_SIZE = 8.0

# Status bar affordance, shown whenever the zoom is not the default one.
LINK_TEXT = "Return to default"
LINK_SHORT = "Reset"
FIT_MARGIN = 16.0

# -- zoom -----------------------------------------------------------------
DEFAULT_ZOOM = 8.0
MIN_ZOOM = 1.0
MAX_ZOOM = 64.0
ZOOM_TAU = 0.045          # seconds; ~95% of the way in 3x tau
# Settling tolerance, in points per canvas pixel. Visual resolution is one
# physical pixel (1/dpi points), so this is already sub-pixel on Retina, and it
# bounds how long refresh() can block on a zoom animation.
SETTLE_EPS = 0.05

# -- animation (seconds) --------------------------------------------------
INSPECT_IN = 0.160
INSPECT_OUT = 0.120
FRAME_TIME = 1.0 / 60.0

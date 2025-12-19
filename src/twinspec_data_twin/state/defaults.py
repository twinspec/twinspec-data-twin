from __future__ import annotations

DEFAULT_GRID_W = 512
DEFAULT_GRID_H = 512

# Default q bounds used if characterization metadata isn't present
DEFAULT_QZ_MIN = 0.0
DEFAULT_QZ_MAX = 2.0
DEFAULT_QXY_MIN = 0.0
DEFAULT_QXY_MAX = 2.0
DEFAULT_Q_UNITS = "1/nm"

# Robust normalization
DEFAULT_CLIP_LO_Q = 0.01
DEFAULT_CLIP_HI_Q = 0.99

# Optional: for log scaling, if you later want it
DEFAULT_LOG_EPS = 1e-9
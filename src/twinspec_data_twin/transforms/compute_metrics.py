from __future__ import annotations

from typing import Any, Dict


def compute_metrics(instrument_state: Dict[str, Any], *, grid_stats: Dict[str, float]) -> Dict[str, float]:
  """
  Fast, non-controversial metrics that are useful for UI feedback.
  """
  geometry = instrument_state.get("geometry") or {}
  acquisition = instrument_state.get("acquisition") or {}

  ai = float(geometry.get("ai_deg") or 0.12)
  exposure = float(acquisition.get("exposure_s") or 1.0)
  frames = float(acquisition.get("frames") or 1.0)
  binning = float(acquisition.get("binning") or 1.0)

  snr_proxy = (exposure * frames) / max(1e-9, binning)
  sat_proxy = min(0.999, 0.6 + 0.08 * exposure + 0.02 * frames)

  out: Dict[str, float] = {
    "ai_deg": ai,
    "snr_proxy": snr_proxy,
    "sat_proxy": sat_proxy,
  }

  # Merge grid stats (clip bounds, nonzero bins, etc.)
  for k, v in grid_stats.items():
    out[str(k)] = float(v)

  return out
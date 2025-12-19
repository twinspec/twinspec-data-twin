from __future__ import annotations

from typing import Any, Dict, List


def extract_linecuts(*, instrument_state: Dict[str, Any], grid: Dict[str, Any]) -> Dict[str, List[float]]:
  """
  Stub until you finalize 2D->1D sector integration in a way you trust.

  Return shape matches the console:
    { "q": [], "inPlane": [], "outOfPlane": [] }
  """
  return {"q": [], "inPlane": [], "outOfPlane": []}
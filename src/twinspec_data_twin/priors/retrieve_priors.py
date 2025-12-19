from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

from twinspec_data_twin.utils.path_resolver import resolve_under_root


def retrieve_priors(
  root: Path,
  priors_rel_path: str = "curated/priors/priors.json",
) -> Dict[str, Any]:
  """
  Load priors JSON from the lakehouse.

  Expected shape (loosely):
  {
    "datasets": [
      {
        "id": "...",
        "label": "...",
        "materialClass": "...",
        "lakehouse": {
          "giwaxs2d_core_path": "...",
          "characterization_json_path": "..."   # optional
        }
      }
    ]
  }
  """
  abs_path = resolve_under_root(root, priors_rel_path)
  if not abs_path.exists():
    raise FileNotFoundError(f"Priors file not found: {abs_path}")

  with abs_path.open("r", encoding="utf-8") as f:
    data = json.load(f)

  if not isinstance(data, dict):
    raise ValueError("priors.json must be a JSON object")

  return data


def find_dataset_binding(priors: Dict[str, Any], dataset_id: str) -> Optional[Dict[str, Any]]:
  datasets = priors.get("datasets") or []
  for d in datasets:
    if d.get("id") == dataset_id:
      return d.get("lakehouse")
  return None
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np

from twinspec_data_twin.state.defaults import (
  DEFAULT_GRID_W,
  DEFAULT_GRID_H,
  DEFAULT_QZ_MIN,
  DEFAULT_QZ_MAX,
  DEFAULT_QXY_MIN,
  DEFAULT_QXY_MAX,
  DEFAULT_Q_UNITS,
  DEFAULT_CLIP_LO_Q,
  DEFAULT_CLIP_HI_Q,
)
from twinspec_data_twin.transforms.compute_metrics import compute_metrics
from twinspec_data_twin.transforms.extract_linecut import extract_linecuts
from twinspec_data_twin.utils.path_resolver import resolve_under_root


def _now_iso() -> str:
  return datetime.now(timezone.utc).isoformat()


def _sha12(obj: Any) -> str:
  seed = json.dumps(obj, sort_keys=True, ensure_ascii=False).encode("utf-8")
  return hashlib.sha256(seed).hexdigest()[:12]


def _to_float(x: Any, fallback: float = 0.0) -> float:
  try:
    v = float(x)
    if np.isfinite(v):
      return v
  except Exception:
    pass
  return fallback


def load_core_csv(abs_path: Path) -> np.ndarray:
  """
  Load digitized core CSV with headers including qz,qxy,intensity.
  Returns Nx3 float array.
  """
  if not abs_path.exists():
    raise FileNotFoundError(f"core csv not found: {abs_path}")

  # structured reading: assume comma delimiter, 1 header line
  data = np.genfromtxt(str(abs_path), delimiter=",", names=True, dtype=None, encoding=None)

  # Support either named columns or raw 3 columns
  if isinstance(data, np.ndarray) and data.dtype.names:
    names = [n.lower() for n in data.dtype.names]
    def _idx(name: str) -> str:
      for n in data.dtype.names:
        if n.lower() == name:
          return n
      raise ValueError(f"core csv missing required header '{name}' in: {abs_path}")

    qz = np.asarray(data[_idx("qz")], dtype=float)
    qxy = np.asarray(data[_idx("qxy")], dtype=float)
    inten = np.asarray(data[_idx("intensity")], dtype=float)
    pts = np.stack([qz, qxy, inten], axis=1)
  else:
    arr = np.asarray(data, dtype=float)
    if arr.ndim != 2 or arr.shape[1] < 3:
      raise ValueError(f"Expected >=3 columns: qz,qxy,intensity in {abs_path}")
    pts = arr[:, :3]

  # filter non-finite
  m = np.isfinite(pts).all(axis=1)
  return pts[m]


def bin_to_grid(
  pts: np.ndarray,
  w: int,
  h: int,
  qz_min: float,
  qz_max: float,
  qxy_min: float,
  qxy_max: float,
) -> Tuple[np.ndarray, np.ndarray]:
  """
  Bin (qz,qxy,intensity) points into a WxH grid using mean intensity per bin.
  Returns (raw_float_grid, count_grid).
  Grid indexing convention:
    - x axis: qxy
    - y axis: qz
  """
  raw_sum = np.zeros((h, w), dtype=np.float64)
  raw_cnt = np.zeros((h, w), dtype=np.uint32)

  dz = (qz_max - qz_min) / max(1, (h - 1))
  dxy = (qxy_max - qxy_min) / max(1, (w - 1))

  qz = pts[:, 0]
  qxy = pts[:, 1]
  inten = pts[:, 2]

  # compute indices
  x = np.rint((qxy - qxy_min) / dxy).astype(int)
  y = np.rint((qz - qz_min) / dz).astype(int)

  m = (x >= 0) & (x < w) & (y >= 0) & (y < h)
  x = x[m]
  y = y[m]
  inten = inten[m]

  # accumulate
  for xi, yi, ii in zip(x, y, inten):
    raw_sum[yi, xi] += float(ii)
    raw_cnt[yi, xi] += 1

  raw = np.zeros((h, w), dtype=np.float64)
  nz = raw_cnt > 0
  raw[nz] = raw_sum[nz] / raw_cnt[nz]

  return raw, raw_cnt


def normalize_grid_quantile(raw: np.ndarray, clip_lo_q: float, clip_hi_q: float) -> Tuple[np.ndarray, float, float]:
  """
  Robust normalize to 0..1 using quantile clipping computed from positive finite values.
  """
  vals = raw[np.isfinite(raw) & (raw > 0)]
  if vals.size == 0:
    return np.zeros_like(raw, dtype=np.float32), 0.0, 1.0

  lo = float(np.quantile(vals, clip_lo_q))
  hi = float(np.quantile(vals, clip_hi_q))
  denom = max(1e-12, hi - lo)

  out = (raw - lo) / denom
  out = np.clip(out, 0.0, 1.0).astype(np.float32)

  return out, lo, hi


def simulate_giwaxs(
  instrument_state: Dict[str, Any],
  *,
  root: Path,
  grid_w: int = DEFAULT_GRID_W,
  grid_h: int = DEFAULT_GRID_H,
  clip_lo_q: float = DEFAULT_CLIP_LO_Q,
  clip_hi_q: float = DEFAULT_CLIP_HI_Q,
) -> Dict[str, Any]:
  """
  Main entry point.
  instrument_state is expected to contain:
    - dataset.id
    - dataset.lakehouse.giwaxs2d_core_path (relative to lakehouse root)
    - optional dataset.lakehouse.characterization_json_path (relative)

  Returns a dict that mirrors the web console payload.
  """
  dataset = instrument_state.get("dataset") or {}
  dataset_id = str(dataset.get("id") or "unknown")
  binding = (dataset.get("lakehouse") or {})

  warnings: List[Dict[str, Any]] = []
  logs: List[Dict[str, Any]] = [{"ts": _now_iso(), "level": "info", "message": f"simulate: dataset={dataset_id}"}]

  # q bounds default
  qz_min, qz_max = DEFAULT_QZ_MIN, DEFAULT_QZ_MAX
  qxy_min, qxy_max = DEFAULT_QXY_MIN, DEFAULT_QXY_MAX
  q_units = DEFAULT_Q_UNITS

  sim_hash = _sha12(instrument_state)
  sim_id = f"sim_{sim_hash}"

  try:
    core_rel = binding.get("giwaxs2d_core_path")
    if not core_rel:
      warnings.append({
        "code": "NO_LAKEHOUSE_BINDING",
        "level": "warn",
        "message": "Dataset has no lakehouse binding; falling back to stub output."
      })
      return {
        "pattern2d": {
          "width": grid_w,
          "height": grid_h,
          "pixels": [0.0] * (grid_w * grid_h),
          "note": "No lakehouse binding."
        },
        "linecuts": {"q": [], "inPlane": [], "outOfPlane": []},
        "metrics": {"ai_deg": _to_float((instrument_state.get("geometry") or {}).get("ai_deg"), 0.12)},
        "warnings": warnings,
        "provenance": {"simId": sim_id, "ts": _now_iso(), "model": "twinspec-data-twin/v0", "datasetId": dataset_id, "hash": sim_hash},
        "logs": logs
      }

    core_abs = resolve_under_root(root, str(core_rel))

    # optional characterization json for q mapping
    char_rel = binding.get("characterization_json_path")
    char_meta = None
    if char_rel:
      char_abs = resolve_under_root(root, str(char_rel))
      if char_abs.exists():
        try:
          char_meta = json.loads(char_abs.read_text(encoding="utf-8"))
          qm = (char_meta.get("q_mapping") if isinstance(char_meta, dict) else None) or {}
          if qm:
            qz_min = _to_float(qm.get("qz_min"), qz_min)
            qz_max = _to_float(qm.get("qz_max"), qz_max)
            qxy_min = _to_float(qm.get("qxy_min"), qxy_min)
            qxy_max = _to_float(qm.get("qxy_max"), qxy_max)
            q_units = str(qm.get("units") or q_units)
        except Exception:
          warnings.append({"code": "CHAR_META_READ_FAIL", "level": "warn", "message": "Failed to read characterization JSON; using default q bounds."})

    pts = load_core_csv(core_abs)
    raw, cnt = bin_to_grid(pts, grid_w, grid_h, qz_min, qz_max, qxy_min, qxy_max)
    pixels2d, clip_lo, clip_hi = normalize_grid_quantile(raw, clip_lo_q, clip_hi_q)

    nonzero_bins = float(np.count_nonzero(cnt))

    # warnings that are cheap + useful
    ai = _to_float((instrument_state.get("geometry") or {}).get("ai_deg"), 0.12)
    if ai < 0.07:
      warnings.append({"code": "AI_LOW", "level": "warn", "message": "αᵢ is low; grazing condition may reduce signal and increase footprint effects."})

    warnings.append({
      "code": "DIGITIZATION_CAVEAT",
      "level": "info",
      "message": "Pattern is digitized from literature figures (not raw detector counts). Treat intensity-derived comparisons as qualitative unless calibrated."
    })

    grid_stats = {
      "qz_min": qz_min,
      "qz_max": qz_max,
      "qxy_min": qxy_min,
      "qxy_max": qxy_max,
      "nonzero_bins": nonzero_bins,
      "clip_lo": float(clip_lo),
      "clip_hi": float(clip_hi),
    }

    metrics = compute_metrics(instrument_state, grid_stats=grid_stats)
    linecuts = extract_linecuts(instrument_state=instrument_state, grid={"raw": raw, "pixels": pixels2d, "count": cnt})

    provenance_extra = {
      "q_units": q_units,
      "core_points": int(pts.shape[0]),
      "core_rel_path": str(core_rel),
      "characterization_rel_path": str(char_rel) if char_rel else "",
      "paper_id": binding.get("paper_id") or "",
      "reference_doi": binding.get("reference_doi") or "",
      "anneal_temp_C": binding.get("anneal_temp_C"),
      "solvent": binding.get("solvent") or "",
      "characterization_id": (char_meta.get("characterization_id") if isinstance(char_meta, dict) else "") or "",
    }

    # flatten pixels row-major (y-major) to match typical web expectations
    pixels_flat = pixels2d.reshape(-1).astype(np.float32).tolist()

    return {
      "pattern2d": {
        "width": grid_w,
        "height": grid_h,
        "pixels": pixels_flat,
        "note": f"Data twin: binned from lakehouse core (qz/qxy {qz_min}–{qz_max}, {qxy_min}–{qxy_max} {q_units})."
      },
      "linecuts": linecuts,
      "metrics": metrics,
      "warnings": warnings,
      "provenance": {
        "simId": sim_id,
        "ts": _now_iso(),
        "model": "twinspec-data-twin/v0",
        "datasetId": dataset_id,
        "hash": sim_hash,
        "extra": provenance_extra
      },
      "logs": logs
    }

  except Exception as e:
    logs.append({"ts": _now_iso(), "level": "error", "message": f"simulate error: {str(e)}"})
    return {
      "error": str(e),
      "warnings": [{"code": "SIM_ERROR", "level": "danger", "message": "Simulation failed; check lakehouse paths and CSV schema."}],
      "logs": logs,
      "pattern2d": {"width": grid_w, "height": grid_h, "pixels": [0.0] * (grid_w * grid_h), "note": "Error fallback."},
      "linecuts": {"q": [], "inPlane": [], "outOfPlane": []},
      "metrics": {}
    }
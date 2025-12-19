# TwinSpec Data Twin

This repo contains the **data digital twin** core logic for TwinSpec:
- priors retrieval (dataset catalog + lakehouse bindings)
- GIWAXS “simulation” (fast transforms on digitized core CSVs)
- metrics + warnings + provenance

It is designed to be called by a web console (Next.js) or any other client.

## What it does today
- Loads a digitized GIWAXS core CSV with columns: `qz,qxy,intensity`
- Bins points into a fixed grid (default 512×512)
- Normalizes intensities with quantile clipping (default 1%–99%)
- Produces:
  - `pattern2d.pixels`: float array in [0,1] suitable for rendering
  - `metrics`: quick scalar metrics
  - `warnings`, `logs`, `provenance`

## What is intentionally deferred
- Scientific linecut extraction (sector integration) beyond stubs
- Absolute intensity calibration
- Instrument-specific corrections

## Install (editable)
```bash
pip install -e .
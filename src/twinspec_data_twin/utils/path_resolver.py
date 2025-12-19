from __future__ import annotations

import os
from pathlib import Path


def lakehouse_root() -> Path:
  """
  Resolve lakehouse root.
  Priority:
  1) TWINSPEC_LAKEHOUSE_ROOT env var (absolute or relative)
  2) ../twinspec-lakehouse relative to current working directory
  """
  env = os.environ.get("TWINSPEC_LAKEHOUSE_ROOT")
  if env:
    return Path(env).expanduser().resolve()
  return (Path.cwd() / ".." / "twinspec-lakehouse").resolve()


def resolve_under_root(root: Path, rel_path: str) -> Path:
  """
  Safely resolve a relative path under a root directory.
  Prevents path traversal outside root.
  """
  root = root.resolve()
  candidate = (root / rel_path).resolve()

  try:
    candidate.relative_to(root)
  except Exception as e:
    raise ValueError(f"Refusing to resolve path outside root: {rel_path}") from e

  return candidate
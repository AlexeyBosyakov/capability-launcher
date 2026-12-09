from pathlib import Path


def safe_join(base: Path, relative: str) -> Path | None:
    root = base.resolve()
    candidate = (root / relative).resolve()
    if candidate == root or not candidate.is_relative_to(root):
        return None
    return candidate

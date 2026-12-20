from collections.abc import Sequence
from pathlib import Path

def _format_natural_list(items: Sequence[object], sep: str = ", ", last_sep: str = " & ") -> str:
    """Format a sequence of values as a natural-language string (Python equivalent of `dpaste`)."""
    vals = [str(x) for x in items]
    if not vals:
        return ""
    if len(vals) == 1:
        return vals[0]
    return f"{sep.join(vals[:-1])}{last_sep}{vals[-1]}"

def find_data_folder(
    start: Path | str | None = None,
    target_name: str = "data",
) -> Path | None:
    """Walk upward from `start` (default: cwd) until a directory contains `target_name`."""
    current = Path.cwd() if start is None else Path(start).resolve()
    if current.is_file():
        current = current.parent

    for directory in (current, *current.parents):
        candidate = directory / target_name
        if candidate.is_dir():
            return directory

    return None
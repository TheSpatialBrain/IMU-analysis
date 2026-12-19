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

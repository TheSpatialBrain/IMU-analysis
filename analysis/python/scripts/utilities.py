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

def generic_header_reader(
    fname: str | Path,
    start_string: str,
    end_string: str,
    lmax: int = 50,
) -> dict[str, Any] | None:
    """Scan a text file for header lines strictly between `start_string` and `end_string`.

    Reads up to `lmax` lines total across both delimiter searches. Returns `None`
    if `start_string` is not found within `lmax` lines, or raises `RuntimeError` if
    `start_string` is found but `end_string` is not reached within `lmax` lines.
    """
    hc: list[str] = []
    rl = " "
    ln = 1
    hsf = False
    hef = False

    with Path(fname).open("r", encoding="utf-8") as con:
        while rl != start_string and ln <= lmax:
            line = con.readline()
            if not line:
                break
            rl = line.strip()
            if rl == start_string:
                hsf = True
            ln += 1

        if not hsf:
            print(f"Header start not found after reading {lmax} lines.")
            return None

        while rl != end_string and ln <= lmax:
            line = con.readline()
            if not line:
                break
            rl = line.strip()
            if rl == end_string:
                hef = True
            hc.append(rl)
            ln += 1

        if not hef:
            raise RuntimeError(f"Header end not found after reading {lmax} lines.")

    header_content = hc[:-1] if len(hc) > 1 else []
    return {
        "header_content": header_content,
        "header_end_line": ln - 1,
    }
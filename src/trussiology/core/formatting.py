"""Number formatting for everything a person reads (GUI, reports, plots)."""

from __future__ import annotations

SUPERSCRIPT = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")
MINUS = "−"  # U+2212, typographic minus for displayed numbers


def _minus(s: str) -> str:
    return MINUS + s[1:] if s.startswith("-") else s


def sci(x: float, decimals: int = 2) -> str:
    if x == 0:
        return "0"
    mantissa, exponent = f"{x:.{decimals}e}".split("e")
    return _minus(f"{mantissa} × 10{str(int(exponent)).translate(SUPERSCRIPT)}")


def _out_of_range(x: float) -> bool:
    return abs(x) < 1e-3 or abs(x) >= 1e4


def num(x: float) -> str:
    """Scientific below 0.001 or from 10,000, otherwise up to four significant figures."""
    if x == 0:
        return "0"
    if _out_of_range(x):
        return sci(x)
    return _minus(f"{x:.4g}")


def signed(x: float) -> str:
    """Like num, with an explicit + for positive values (member chips)."""
    s = num(x)
    return "+" + s if x > 0 else s


def matrix_entry(x: float) -> str:
    """Four significant figures in every stiffness-matrix entry."""
    if x == 0:
        return "0"
    if _out_of_range(x):
        return sci(x, 3)
    return _minus(f"{x:.4g}")


def with_unit(x: float, unit: str) -> str:
    return f"{num(x)} {unit}"


_FROM_SUPERSCRIPT = str.maketrans("⁻⁰¹²³⁴⁵⁶⁷⁸⁹", "-0123456789")


def parse_num(text: str) -> float:
    """Read a typed number: plain, Python e format, or the displayed '× 10ⁿ' form."""
    t = text.strip().replace(MINUS, "-").replace(",", "").replace(" ", "")
    if "×10" in t:
        mantissa, exponent = t.split("×10", 1)
        t = f"{mantissa}e{exponent.translate(_FROM_SUPERSCRIPT)}"
    value = float(t)
    if value != value or value in (float("inf"), float("-inf")):
        raise ValueError("not a finite number")
    return value

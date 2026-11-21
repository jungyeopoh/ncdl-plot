"""Simple text notation -> matplotlib mathtext (R-FONT-02, R-FONT-04).

Notation:  V_{DS} (V)   I_{D} (\\mu A)   10^{-3}   \\Delta V_{eff}   t_{pw}
- `_{..}` subscript, `^{..}` superscript, attached to the word right before it.
- `\\mu`, `\\tau`, `\\Delta` ... become Unicode Greek letters in the same font.
- A hyphen before a number becomes a true minus sign (U+2212).
- Strings that already contain `$` are passed through unchanged.
"""
from __future__ import annotations

import re

GREEK = {
    "mu": "µ", "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ",
    "epsilon": "ε", "zeta": "ζ", "eta": "η", "theta": "θ", "kappa": "κ",
    "lambda": "λ", "nu": "ν", "xi": "ξ", "pi": "π", "rho": "ρ",
    "sigma": "σ", "tau": "τ", "phi": "φ", "chi": "χ", "psi": "ψ",
    "omega": "ω", "Gamma": "Γ", "Delta": "Δ", "Theta": "Θ", "Lambda": "Λ",
    "Sigma": "Σ", "Phi": "Φ", "Psi": "Ψ", "Omega": "Ω",
    "deg": "°", "pm": "±", "times": "×", "cdot": "·", "infty": "∞",
    "AA": "Å", "ohm": "Ω", "minus": "−",
}
# "\mu A" -> "µA" and "\Delta V" -> "ΔV" (space before a letter is absorbed); "\tau = 1" keeps its space
_GREEK_RE = re.compile(r"\\(" + "|".join(sorted(GREEK, key=len, reverse=True)) + r")(?![A-Za-z])(?: (?=[A-Za-z]))?")
_MINUS_RE = re.compile(r"(^|[\s(=,:/\[{])-(?=\.?\d)")
_SCRIPT_RE = re.compile(r"(?P<base>[^\s_^{}$]*)(?P<scripts>(?:[_^]\{[^{}]*\})+)")
_MATH_SPECIAL = re.compile(r"([%#&$\\])")


def _math_escape(s: str) -> str:
    s = _MATH_SPECIAL.sub(r"\\\1", s)
    return s.replace(" ", r"\ ")


def to_mathtext(s: str | None) -> str:
    if not s:
        return ""
    if "$" in s:
        return s
    s = _GREEK_RE.sub(lambda m: GREEK[m.group(1)], s)
    s = _MINUS_RE.sub(lambda m: m.group(1) + "−", s)

    def repl(m: re.Match) -> str:
        base = _math_escape(m.group("base"))
        scripts = re.sub(r"([_^])\{([^{}]*)\}", lambda g: g.group(1) + "{" + _math_escape(g.group(2)) + "}",
                         m.group("scripts"))
        if not base:
            base = r"\mathregular{}"
        return "$" + base + scripts + "$"

    return _SCRIPT_RE.sub(repl, s)


def plain(s: str | None) -> str:
    """Notation -> plain text (for file names, legends in reports)."""
    if not s:
        return ""
    s = _GREEK_RE.sub(lambda m: GREEK[m.group(1)], s)
    return re.sub(r"[_^]\{([^{}]*)\}", r"\1", s)


def to_html(s: str | None) -> str:
    """Notation -> Qt rich text (for GUI labels): V_{G} -> V<sub>G</sub>, 10^{-3} -> 10<sup>-3</sup>."""
    if not s:
        return ""
    s = s.replace("$", "")
    s = _GREEK_RE.sub(lambda m: GREEK[m.group(1)], s)
    s = _MINUS_RE.sub(lambda m: m.group(1) + "\u2212", s)
    s = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    s = re.sub(r"_\{([^{}]*)\}", r"<sub>\1</sub>", s)
    s = re.sub(r"\^\{([^{}]*)\}", r"<sup>\1</sup>", s)
    return s

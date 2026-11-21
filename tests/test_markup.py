from ncdlplot.core.markup import plain, to_mathtext


def test_subscript_wrapped_in_math():
    assert to_mathtext("V_{DS} (V)") == r"$V_{DS}$ (V)"


def test_greek_and_units():
    assert to_mathtext(r"I_{D} (\mu A)") == "$I_{D}$ (µA)"
    assert to_mathtext(r"\tau = 0.37 ms") == "τ = 0.37 ms"
    assert to_mathtext(r"\Delta V_{eff} (V)") == "$ΔV_{eff}$ (V)"


def test_minus_sign():
    assert to_mathtext("V_{GS} = -0.5 V") == "$V_{GS}$ = −0.5 V"
    assert to_mathtext("10^{-3}") == "$10^{\u22123}$"


def test_spaces_inside_scripts_escaped():
    assert to_mathtext("I_{on/off}") == "$I_{on/off}$"
    assert to_mathtext("t_{pulse width}") == r"$t_{pulse\ width}$"


def test_passthrough_and_plain():
    assert to_mathtext("$x^2$") == "$x^2$"
    assert plain(r"I_{D} (\mu A)") == "ID (µA)"


def test_html_for_gui():
    from ncdlplot.core.markup import to_html
    assert to_html("V_{GS} = -1.5 V") == "V<sub>GS</sub> = −1.5 V"
    assert to_html("10^{-3} cm^{2}/Vs") == "10<sup>−3</sup> cm<sup>2</sup>/Vs"
    assert to_html("a<b") == "a&lt;b"

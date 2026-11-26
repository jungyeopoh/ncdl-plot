"""O-016: more axis scales (Origin axis types). Probability = normal probability axis for CDF plots."""

import math

import numpy as np
import pandas as pd

from ncdlplot.core import ticks as T
from ncdlplot.core.spec import Axis, DataSource, FigureSpec, Series
from ncdlplot.pipeline import render


def test_norm_ppf_matches_known_quantiles():
    p = np.array([0.001, 0.025, 0.5, 0.84134474606854, 0.975, 0.999])
    z = T.norm_ppf(p)
    assert np.allclose(z, [-3.090232306, -1.959963985, 0.0, 1.0, 1.959963985, 3.090232306], atol=1e-7)
    assert np.allclose(T.norm_cdf(z), p, atol=1e-9)


def _cdf_spec(tmp_path, scale):
    rng = np.random.default_rng(3)
    p = tmp_path / "r.csv"
    pd.DataFrame({"R": rng.lognormal(math.log(1e4), 0.3, 60)}).to_csv(p, index=False)
    s = Series(data="d", x="R", y="R", stat="cdf", kind="scatter")
    return FigureSpec(name="cdf", data={"d": DataSource(path=str(p))}, series=[s],
                      x=Axis(title="Resistance (Ω)", scale="log"),
                      y=Axis(title="Cumulative probability (%)", scale=scale, range=(0, 100), major=20))


def test_probability_axis_for_a_cdf(tmp_path):
    res = render(_cdf_spec(tmp_path, "probability"))
    ax = res.ax
    assert ax.get_yscale() == "function"
    ticks = [float(t) for t in ax.get_yticks()]
    assert ticks and set(ticks) <= set(T.PROB_TICKS) and 50.0 in ticks
    lo, hi = ax.get_ylim()
    assert 0 < lo < 5 and 95 < hi < 100                          # 0 % and 100 % (the CDF default) are not usable
    # equal steps in z: 50 % sits halfway between 1 % and 99 % on the page
    y = ax.transData.transform([(1e4, 1.0), (1e4, 50.0), (1e4, 99.0)])[:, 1]
    assert abs((y[1] - y[0]) - (y[2] - y[1])) < 1e-6
    # a lognormal sample looks like a straight line on log X x probability Y
    pts = ax.transData.transform(np.column_stack(ax.get_lines()[0].get_data()))
    r = np.corrcoef(pts[:, 0], pts[:, 1])[0, 1]
    assert r > 0.97


def test_linear_cdf_unchanged(tmp_path):
    res = render(_cdf_spec(tmp_path, "linear"))
    assert res.ax.get_yscale() == "linear" and tuple(res.ax.get_ylim()) == (0.0, 100.0)

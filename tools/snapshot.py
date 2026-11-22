"""Refactor guard: render a fixed set of figures and compare them with a stored baseline.

A refactor must not change any figure. This renders
  - every benchmark case (R7a specs + automatic plots of the shared samples),
  - every built-in preset on a set of synthetic samples (through the GUI session, like the window does),
  - automatic plots of a fixed selection of the PI's Keithley files (only where samples/private exists),
and records, per case, a hash of the figure spec and a hash of the 150 dpi PNG.

  python tools/snapshot.py --save        write benchmarks/out/snapshot_baseline.json
  python tools/snapshot.py               compare with the baseline; exit 1 and list the cases that changed

The baseline stays out of git (benchmarks/out/): it names private files and depends on the fonts installed.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import sys
import warnings
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
warnings.filterwarnings("ignore")

BASE = ROOT / "benchmarks" / "out" / "snapshot_baseline.json"
PRESET_SAMPLES = ["transfer_keithley_like.csv", "keithley_transfer_like.xls", "output_long.csv", "memristor_iv.txt",
                  "ltp_ltd.csv", "ppf.csv", "retention.csv", "pulse_response.csv", "raman.csv"]


def _png_hash(fig) -> str:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, facecolor="white", metadata={"Software": None})
    return hashlib.sha1(buf.getvalue()).hexdigest()[:16]


def _spec_hash(spec) -> str:
    d = spec.model_dump(mode="json")
    d.pop("program_version", None)
    for src in (d.get("data") or {}).values():   # paths differ between machines
        if isinstance(src, dict):
            src["path"] = Path(src.get("path", "")).name
            src.pop("sha256", None)
    return hashlib.sha1(json.dumps(d, sort_keys=True).encode()).hexdigest()[:16]


def private_files(n: int = 24) -> list[Path]:
    raw = ROOT / "samples" / "private" / "RawData"
    if not raw.exists():
        return []
    files = sorted(p for p in raw.rglob("*") if p.suffix.lower() in (".xls", ".xlsx"))
    step = max(1, len(files) // n)
    return files[::step][:n]


def cases():
    import bench
    from ncdlplot.core.renderer import render
    for name, make in bench.cases():
        def run(make=make, name=name):
            spec, base = make()
            spec = spec.model_copy(update={"name": name})
            res = render(spec, base)
            return spec, res
        yield "bench/" + name, run

    from ncdlplot.core import preset as presets
    from ncdlplot.gui.session import Session
    syn = ROOT / "samples" / "synthetic"
    for pr, _path, _builtin in presets.available(user_dir=ROOT / "_no_user_presets_"):
        for s in PRESET_SAMPLES:
            def run(pr=pr, s=s):
                ses = Session()
                ses.preset = pr
                ses.load(syn / s)
                res = ses.render()
                return ses.spec, res
            yield f"preset/{pr.name}/{s}", run

    for p in private_files():
        def run(p=p):
            ses = Session()
            ses.load(p)
            res = ses.render()
            return ses.spec, res
        yield "private/" + p.relative_to(ROOT / "samples" / "private").as_posix(), run


def snapshot() -> dict:
    import matplotlib.pyplot as plt
    out = {}
    for name, run in cases():
        try:
            spec, res = run()
            out[name] = {"spec": _spec_hash(spec), "png": _png_hash(res.fig)}
            plt.close(res.fig)
        except Exception as e:  # noqa: BLE001  a case that fails is a result too
            out[name] = {"error": f"{type(e).__name__}: {e}"[:200]}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--save", action="store_true")
    a = ap.parse_args()
    snap = snapshot()
    if a.save:
        BASE.parent.mkdir(parents=True, exist_ok=True)
        BASE.write_text(json.dumps(snap, indent=1, ensure_ascii=False), encoding="utf-8")
        errs = sum(1 for v in snap.values() if "error" in v)
        print(f"baseline saved: {len(snap)} cases ({errs} with errors) -> {BASE}")
        return 0
    base = json.loads(BASE.read_text(encoding="utf-8"))
    changed = []
    for k in sorted(set(base) | set(snap)):
        if base.get(k) != snap.get(k):
            changed.append((k, base.get(k), snap.get(k)))
    for k, b, s in changed:
        what = "spec+png" if b and s and b.get("spec") != s.get("spec") else "png" if b and s else "missing"
        print(f"CHANGED [{what}] {k}\n    before {b}\n    after  {s}")
    print(f"{len(snap)} cases, {len(changed)} changed")
    return 1 if changed else 0


if __name__ == "__main__":
    sys.exit(main())

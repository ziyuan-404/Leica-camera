"""Fit one 3x3 linear-light colour matrix per simulation look for the viewfinder preview.

The finder cannot run AnyCam per frame, so the camera applies a SurfaceControl colour
transform that approximates each look's hue, saturation and white balance. Each matrix
maps linear sRGB (the stock preview) to the look's linear sRGB output, fitted on a
synthetic patch set rendered through the real engines (the patches are fed as a camera
whose primaries are sRGB). Luminance of grey is normalised to 1 so the transform does
not change brightness; tone is left to the stock preview.

Writes app-src/AnyCamPreviewLooks.java.
"""
import argparse
import itertools
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
WORKTREE = HERE.parents[3]
sys.path[:0] = [str(HERE), str(HERE.parent / "dcp"), str(WORKTREE / "build/dcp/AnyCam")]

import render  # noqa: E402
from anycam.core.color import ACR3_GREY_IN, SRGB_TO_XYZ  # noqa: E402
from anycam.core.dcp import DcpProfile  # noqa: E402
from anycam.core.raw import RawFrame  # noqa: E402

Y = np.array([.2126, .7152, .0722])


def patches():
    rng = np.random.default_rng(7)
    hues = np.linspace(0, 1, 24, endpoint=False)
    rows = []
    for h, s, v in itertools.product(hues, (.25, .5, .8), (.35, .6, .85)):
        i = int(h * 6); f = h * 6 - i
        p, q, t = v * (1 - s), v * (1 - f * s), v * (1 - (1 - f) * s)
        rows.append([(v, t, p), (q, v, p), (p, v, t), (p, q, v), (t, p, v), (v, p, q)][i % 6])
    rows += [(g, g, g) for g in np.linspace(.2, .9, 8)]
    rows += list(rng.uniform(.15, .9, (1024 - len(rows), 3)))
    enc = np.array(rows[:1024], dtype=np.float32)
    lin = np.where(enc <= .04045, enc / 12.92, ((enc + .055) / 1.055) ** 2.4)
    return lin.reshape(32, 32, 3).astype(np.float32)


def srgb_camera():
    m = np.linalg.inv(SRGB_TO_XYZ)
    return DcpProfile(name="sRGB camera", cm=[m, m], fm=None, t1=2856.0, t2=6504.0)


def render_look(mode, settings, profiles):
    lin = patches()
    # Scene grey 0.18 -> raw grey ACR3_GREY_IN, as scene_exposure expects.
    cam = lin * (ACR3_GREY_IN / .18) * .55
    frame = RawFrame(cam_rgb=cam, wb=np.ones(3), neutral=np.ones(3), flip=0, raf_dr_ev=None,
                     dng_baseline_ev=0.0, ev100=None, iso=100.0)
    with TemporaryDirectory() as td:
        sp = Path(td) / "s.json"
        sp.write_text(__import__("json").dumps(settings))
        out = Path(td) / "o.png"
        parser = argparse.ArgumentParser()
        render.add_render_options(parser)
        args = parser.parse_args(["--mode", mode, "--leica-profiles", str(profiles), "--device", "cpu",
                                  "--settings", str(sp)])
        args.output = out
        render.configure_simulation(parser, args)
        import os
        os.environ["ANYCAM_ADOBE_DIR"] = str(profiles)
        render.render_frame(args, srgb_camera(), frame, "wide", perf_counter())
        enc = np.asarray(Image.open(out).convert("RGB")).astype(np.float32) / 255
    out_lin = np.where(enc <= .04045, enc / 12.92, ((enc + .055) / 1.055) ** 2.4)
    return lin.reshape(-1, 3), out_lin.reshape(-1, 3)


def fit(src, dst):
    keep = (dst.max(axis=1) < .97) & (dst.min(axis=1) > .01)
    a, b = src[keep], dst[keep]
    # Fit on chromaticity-normalised data so the tone curve does not dominate.
    a = a / (a @ Y)[:, None]
    b = b / (b @ Y)[:, None]
    m, *_ = np.linalg.lstsq(a, b, rcond=None)
    m = m.T
    # Blue carries little luminance, so its row can blow up on strong looks; the finder
    # only needs the direction of the look, so pull every look toward identity.
    m = np.eye(3) + np.clip(m - np.eye(3), -.6, .6) * .8
    m /= Y @ m @ np.ones(3)
    return m


def variants():
    yield "m9", {}
    yield "m9.mono", {"mono": True}
    yield "m10r", {}
    yield "m10r.mono", {"mono": True}
    for film in ("standard", "vivid", "natural"):
        yield f"m240p.film.{film}", {"film": film}
    yield "m240p.mono", {"mono": True}
    from anycam.engines.fuji import X100VI_FILMS
    for film in X100VI_FILMS:
        yield f"fuji.film.{film}", {"film": film}
    for look in ("x9u", "x8u", "x7u"):
        yield f"oppo.look.{look}", {"look": look}
    for look in ("standard", "saturated", "extra_contrast", "lighten", "old_standard", "reproduction"):
        yield f"x2d.look.{look}", {"look": look}
    from anycam.engines.film import load_catalog
    for stock in load_catalog():
        yield f"film.film.{stock['id']}", {"film": stock["id"], "grain": False, "halation": False}
    for look in ("none",) + render.ARRI_LOOKS:
        yield f"arri.look.{look}", {"look": look}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("profiles", type=Path, help="folder with the target Adobe DCPs (and ../arri)")
    a = p.parse_args()
    table = {}
    for key, settings in variants():
        mode = key.split(".")[0]
        try:
            src, dst = render_look(mode, settings, a.profiles)
        except Exception as error:  # keep going; a missing look just has no preview tint
            print("skip", key, error)
            continue
        table[key] = fit(src, dst)
        print(key, np.round(table[key], 3).tolist())
    lines = [
        "package com.kobbin.leicaflavor;",
        "",
        "import java.util.HashMap;",
        "import java.util.Map;",
        "",
        "/** Generated by experiments/anycam/fit_preview.py. Row-major 3x3 linear-light matrices that",
        " *  approximate each AnyCam look in the viewfinder (grey luminance normalised to 1). */",
        "final class AnyCamPreviewLooks {",
        "    private static final Map<String, float[]> LOOKS = new HashMap<>();",
        "",
        "    static {",
    ]
    for key, m in table.items():
        values = ", ".join(f"{v:.5f}f" for v in m.ravel())
        lines.append(f'        LOOKS.put("{key}", new float[]{{{values}}});')
    lines += [
        "    }",
        "",
        "    private AnyCamPreviewLooks() {}",
        "",
        "    /** Most specific match for mode + option, e.g. (\"fuji\", \"film\", \"velvia\"), else the mode default. */",
        "    static float[] matrix(String mode, String key, String value, boolean mono) {",
        "        if (mono && LOOKS.containsKey(mode + \".mono\")) return LOOKS.get(mode + \".mono\");",
        "        float[] exact = key == null ? null : LOOKS.get(mode + \".\" + key + \".\" + value);",
        "        if (exact != null) return exact;",
        "        float[] base = LOOKS.get(mode);",
        "        if (base != null) return base;",
        "        for (Map.Entry<String, float[]> e : LOOKS.entrySet()) if (e.getKey().startsWith(mode + \".\")) return e.getValue();",
        "        return null;",
        "    }",
        "}",
        "",
    ]
    out = HERE.parents[1] / "app-src/AnyCamPreviewLooks.java"
    out.write_text("\n".join(lines), encoding="utf-8")
    print("wrote", out, len(table))


if __name__ == "__main__":
    main()

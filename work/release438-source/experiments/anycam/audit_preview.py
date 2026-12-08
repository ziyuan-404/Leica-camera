"""Compare each AnyCam look's viewfinder preview with the photo the engine renders.

The finder shows the stock preview through one 3x3 matrix per look (AnyCamPreviewLooks,
fitted by fit_preview.py at a single D65 scene, grey luminance normalised, tone left to
the stock preview). This audit measures how far the real render departs from that.

Run on the phone runtime (needs torch + AnyCam):
  audit_preview.py synth OUTDIR --profiles /opt/leica/test/profiles
      renders a patch chart lit at several colour temperatures through every look
  audit_preview.py jobs OUTDIR --profiles ... JOBDIR...
      renders saved camera jobs (RAW16 + capture json + scene-result) through every look
Run on the PC (numpy + Pillow only):
  audit_preview.py analyze OUTDIR --looks app-src/AnyCamPreviewLooks.java [--stock JOBDIR...]
"""
import argparse
import json
import re
import sys
import tempfile
from pathlib import Path
from time import perf_counter

import numpy as np

HERE = Path(__file__).resolve().parent
CCTS = (3000, 4500, 6500, 8000)
# (mode, settings) of each simulation's default look; --all checks every preview look.
LOOKS = (
    ("m9", {}), ("m10r", {}), ("m240p", {"film": "standard"}), ("fuji", {"film": "provia"}),
    ("oppo", {"look": "x9u"}), ("x2d", {"look": "standard"}), ("x2d", {"look": "saturated"}),
    ("film", {"film": "portra400", "grain": False, "halation": False}), ("arri", {"look": "none"}),
)


def look_key(mode, settings):
    if mode in ("m240p", "fuji", "film") and "film" in settings:
        return f"{mode}.film.{settings['film']}"
    if mode in ("oppo", "x2d", "arri") and "look" in settings:
        return f"{mode}.look.{settings['look']}"
    return mode


def srgb_decode(enc):
    return np.where(enc <= .04045, enc / 12.92, ((enc + .055) / 1.055) ** 2.4)


def srgb_encode(lin):
    lin = np.clip(lin, 0, 1)
    return np.where(lin <= .0031308, 12.92 * lin, 1.055 * lin ** (1 / 2.4) - .055)


def patches():
    """Same chart as fit_preview.py: 24 hues x 3 sat x 3 val, 8 greys, random fill (32x32)."""
    rng = np.random.default_rng(7)
    rows = []
    for h in np.linspace(0, 1, 24, endpoint=False):
        for s in (.25, .5, .8):
            for v in (.35, .6, .85):
                i = int(h * 6); f = h * 6 - i
                p, q, t = v * (1 - s), v * (1 - f * s), v * (1 - (1 - f) * s)
                rows.append([(v, t, p), (q, v, p), (p, v, t), (p, q, v), (t, p, v), (v, p, q)][i % 6])
    rows += [(g, g, g) for g in np.linspace(.2, .9, 8)]
    rows += list(rng.uniform(.15, .9, (1024 - len(rows), 3)))
    return srgb_decode(np.array(rows[:1024], dtype=np.float64)).reshape(32, 32, 3)


GREY_IDX = slice(216, 224)
CHROMA_IDX = slice(0, 216)


# ----------------------------------------------------------------------------- phone side

def _setup(profiles):
    sys.path[:0] = [str(HERE), str(HERE.parent / "dcp"), "/opt/leica/test/AnyCam"]
    import os
    os.environ["ANYCAM_ADOBE_DIR"] = str(profiles)
    import render
    return render


def _args(render, mode, settings, profiles, out, extra=()):
    parser = argparse.ArgumentParser()
    render.add_render_options(parser)
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fp:
        json.dump(settings, fp)
    args = parser.parse_args(["--mode", mode, "--leica-profiles", str(profiles), "--device", "cpu",
                              "--settings", fp.name, *extra])
    args.output = out
    render.configure_simulation(parser, args)
    return args


def all_looks():
    """Every look the finder has a matrix for (same list as fit_preview.py)."""
    import fit_preview
    return [(key.split(".")[0], settings) for key, settings in fit_preview.variants()]


def run_synth(a):
    render = _setup(a.profiles)
    looks = all_looks() if a.all else LOOKS
    from anycam.core.color import ACR3_GREY_IN, SRGB_TO_XYZ, XYZ_D65, cat_bradford, white_xyz_from_cct_duv
    from anycam.core.dcp import DcpProfile
    from anycam.core.raw import RawFrame

    m = np.linalg.inv(SRGB_TO_XYZ)
    camera = DcpProfile(name="sRGB camera", cm=[m, m], fm=None, t1=2856.0, t2=6504.0)
    lin = patches()
    a.out.mkdir(parents=True, exist_ok=True)
    np.save(a.out / "patches.npy", lin)
    for cct in CCTS:
        white = white_xyz_from_cct_duv(float(cct), float(a.duv))
        white = white / white[1]
        xyz = lin.reshape(-1, 3) @ SRGB_TO_XYZ.T @ cat_bradford(XYZ_D65, white).T
        cam = xyz @ m.T
        neutral = m @ white
        scale = neutral.max()
        cam = (cam / scale).reshape(32, 32, 3) * (ACR3_GREY_IN / .18) * .55
        neutral = neutral / scale
        for mode, settings in looks:
            key = look_key(mode, settings) if "mono" not in settings else f"{mode}.mono"
            out = a.out / f"synth-{key}-{cct}.png"
            if out.exists():
                continue
            frame = RawFrame(cam_rgb=cam.astype(np.float32), wb=1 / neutral, neutral=neutral, flip=0,
                             raf_dr_ev=None, dng_baseline_ev=0.0, ev100=None, iso=100.0)
            try:
                args = _args(render, mode, settings, a.profiles, out)
                render.render_frame(args, camera, frame, "wide", perf_counter())
            except Exception as error:
                print("skip", key, cct, repr(error), flush=True)


def run_jobs(a):
    render = _setup(a.profiles)
    import replay
    from anycam.core.raw import load_raw

    a.out.mkdir(parents=True, exist_ok=True)
    looks = all_looks() if a.all else LOOKS
    for job in a.job:
        tok = job.name
        capture = json.loads((job / f"{tok}.json").read_text())
        scene = json.loads((job / "scene-result.json").read_text())
        neutral = replay.neutral_from_gains(scene["gains"])
        raw = np.memmap(job / f"{tok}.raw16", dtype="<u2", mode="r", shape=(3072, 4096))
        with tempfile.TemporaryDirectory() as work:
            dng = Path(work) / "c.dng"
            replay.temporary_dng(dng, raw, capture, 6, neutral)
            frame0 = load_raw(dng, half_size=True)
        # Quarter resolution (1024x768) is plenty for median brightness / neutral / saturation.
        c = frame0.cam_rgb
        h, w = c.shape[0] // 2 * 2, c.shape[1] // 2 * 2
        frame0.cam_rgb = np.ascontiguousarray(c[:h, :w].reshape(h // 2, 2, w // 2, 2, 3).mean((1, 3)), dtype=np.float32)
        ev = scene.get("exposureNs")
        frame0.iso = scene.get("iso", 100)
        frame0.ev100 = np.log2(scene["aperture"] ** 2 / (ev * 1e-9)) if ev else None
        frame0.neutral = neutral
        for mode, settings in looks:
            if a.modes and mode not in a.modes:
                continue
            key = look_key(mode, settings) if "mono" not in settings else f"{mode}.mono"
            out = a.out / f"job-{tok}-{key}.jpg"
            if out.exists():
                continue
            try:
                source = render.calibrated_profile(a.calibration, "wide", mode)
                args = _args(render, mode, settings, a.profiles, out)
                frame = type(frame0)(**{k: getattr(frame0, k) for k in frame0.__dataclass_fields__})
                render.render_frame(args, source, frame, "wide", perf_counter())
            except Exception as error:
                print("skip", tok, key, repr(error), flush=True)


# ----------------------------------------------------------------------------- PC side

def preview_matrices(java):
    text = Path(java).read_text(encoding="utf-8")
    out = {}
    for key, body in re.findall(r'LOOKS\.put\("([^"]+)", new float\[\]\{([^}]*)\}', text):
        out[key] = np.array([float(v.rstrip("f")) for v in body.split(",")]).reshape(3, 3)
    return out


def lab(lin):
    from_srgb = np.array([[.4124564, .3575761, .1804375], [.2126729, .7151522, .0721750], [.0193339, .1191920, .9503041]])
    xyz = lin @ from_srgb.T / np.array([.95047, 1.0, 1.08883])
    f = np.where(xyz > (6 / 29) ** 3, np.cbrt(np.maximum(xyz, 0)), xyz / (3 * (6 / 29) ** 2) + 4 / 29)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def load_lin(path, size=None):
    from PIL import Image
    image = Image.open(path).convert("RGB")
    if size:
        image = image.resize(size, Image.BILINEAR)
    return srgb_decode(np.asarray(image, dtype=np.float64) / 255)


Y = np.array([.2126, .7152, .0722])


def synth_keys(out):
    keys = {}
    for path in out.glob("synth-*-*.png"):
        key, cct = path.stem[len("synth-"):].rsplit("-", 1)
        keys.setdefault(key, []).append(int(cct))
    return {k: sorted(v) for k, v in sorted(keys.items())}


def analyze_synth(out, mats):
    """Finder (patch x matrix, at the photo's grey luminance) vs engine photo, per look and CCT."""
    if not (out / "patches.npy").exists():
        return {}
    lin = np.load(out / "patches.npy").reshape(-1, 3)
    print("\n== 合成色块：取景预览矩阵 vs 引擎成片（色度比较；亮度按灰阶对齐）")
    print(f"{'look':32s} {'CCT':>5s} {'灰Δab':>6s} {'成片灰a*':>7s} {'成片灰b*':>7s} {'预览灰a*':>7s} {'预览灰b*':>7s} "
          f"{'色ΔE中位':>8s} {'色ΔE90%':>8s} {'饱和比':>6s}")
    rows = {}
    for key, ccts in synth_keys(out).items():
        m = mats.get(key)
        if m is None:
            print(f"{key:32s} 没有预览矩阵")
            continue
        for cct in ccts:
            photo = load_lin(out / f"synth-{key}-{cct}.png").reshape(-1, 3)
            preview = np.clip(lin @ m.T, 0, None)
            scale = (photo[GREY_IDX] @ Y).mean() / max((preview[GREY_IDX] @ Y).mean(), 1e-6)
            lp, lq = lab(photo), lab(preview * scale)
            gp, gq = lp[GREY_IDX, 1:].mean(0), lq[GREY_IDX, 1:].mean(0)
            de_grey = float(np.hypot(*(gp - gq)))
            d = np.hypot(lp[CHROMA_IDX, 1] - lq[CHROMA_IDX, 1], lp[CHROMA_IDX, 2] - lq[CHROMA_IDX, 2])
            sat = np.hypot(*lp[CHROMA_IDX, 1:].T).mean() / max(np.hypot(*lq[CHROMA_IDX, 1:].T).mean(), 1e-6)
            rows[(key, cct)] = dict(grey=de_grey, pa=gp[0], pb=gp[1], qa=gq[0], qb=gq[1],
                                    med=float(np.median(d)), p90=float(np.percentile(d, 90)), sat=float(sat))
            print(f"{key:32s} {cct:5d} {de_grey:6.1f} {gp[0]:7.1f} {gp[1]:7.1f} {gq[0]:7.1f} {gq[1]:7.1f} "
                  f"{np.median(d):8.1f} {np.percentile(d, 90):8.1f} {sat:6.2f}")
    return rows


def analyze_jobs(out, mats, stock_dirs):
    """Stock JPEG x preview matrix (= what the finder shows) vs the AnyCam photo of the same RAW."""
    print("\n== 实拍任务：原厂 JPEG×预览矩阵（≈取景）vs AnyCam 成片")
    print(f"{'job':18s} {'look':32s} {'ΔEV':>6s} {'中性a*差':>8s} {'中性b*差':>8s} {'饱和比':>6s}")
    rows = {}
    for job in stock_dirs:
        tok = job.name
        stock_path = next((p for p in job.glob("IMG_*.jpg")), None)
        if stock_path is None:
            continue
        stock = load_lin(stock_path, (512, 384)).reshape(-1, 3)
        for path in sorted(out.glob(f"job-{tok}-*.jpg")):
            key = path.stem[len(f"job-{tok}-"):]
            if key not in mats:
                continue
            photo = load_lin(path, (512, 384)).reshape(-1, 3)
            preview = np.clip(stock @ mats[key].T, 0, 1)
            ev = np.log2(np.median(photo @ Y) / max(np.median(preview @ Y), 1e-6))
            lp, lq = lab(photo), lab(preview)
            c = np.hypot(lq[:, 1], lq[:, 2])
            sel = (c < np.percentile(c, 30)) & (lq[:, 0] > 20) & (lq[:, 0] < 95)
            da, db = lp[sel, 1].mean() - lq[sel, 1].mean(), lp[sel, 2].mean() - lq[sel, 2].mean()
            sat = np.hypot(lp[:, 1], lp[:, 2]).mean() / max(np.hypot(lq[:, 1], lq[:, 2]).mean(), 1e-6)
            rows[(tok, key)] = dict(ev=float(ev), da=float(da), db=float(db), sat=float(sat))
            print(f"{tok:18s} {key:32s} {ev:+6.2f} {da:+8.1f} {db:+8.1f} {sat:6.2f}")
    return rows


def summary(synth, jobs):
    """One line per look: worst problems first."""
    looks = sorted({k for k, _ in synth} | {k for _, k in jobs})
    print("\n== 汇总（每个风格；合成=4个色温，实拍=各任务的中位数）")
    print(f"{'look':32s} {'D65灰Δab':>8s} {'最差灰Δab':>9s} {'色ΔE中位':>8s} {'饱和比':>6s} | {'实拍ΔEV':>7s} {'中性Δa':>6s} {'中性Δb':>6s} {'饱和比':>6s}  问题")
    flagged = []
    for key in looks:
        s = [v for (k, c), v in synth.items() if k == key]
        d65 = synth.get((key, 6500))
        j = [v for (t, k), v in jobs.items() if k == key]
        med = lambda rows, f: float(np.median([r[f] for r in rows])) if rows else float("nan")
        issues = []
        if d65 and d65["grey"] > 3: issues.append("D65白点")
        if s and med(s, "med") > 6: issues.append("色相/饱和")
        if j and abs(med(j, "ev")) > .5: issues.append("亮度")
        if j and np.hypot(med(j, "da"), med(j, "db")) > 4: issues.append("实拍白点")
        if j and not .75 < med(j, "sat") < 1.33: issues.append("实拍饱和")
        if issues: flagged.append(key)
        print(f"{key:32s} {d65['grey'] if d65 else float('nan'):8.1f} {max((r['grey'] for r in s), default=float('nan')):9.1f} "
              f"{med(s, 'med'):8.1f} {med(s, 'sat'):6.2f} | {med(j, 'ev'):+7.2f} {med(j, 'da'):+6.1f} {med(j, 'db'):+6.1f} "
              f"{med(j, 'sat'):6.2f}  {' '.join(issues)}")
    print(f"\n有问题的风格 {len(flagged)}/{len(looks)}: {' '.join(flagged)}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("synth"); s.add_argument("out", type=Path); s.add_argument("--profiles", type=Path, required=True)
    s.add_argument("--duv", type=float, default=0.0, help="light source tint off the Planckian locus")
    s.add_argument("--all", action="store_true", help="every preview look, not just the defaults")
    j = sub.add_parser("jobs"); j.add_argument("out", type=Path); j.add_argument("job", type=Path, nargs="+")
    j.add_argument("--profiles", type=Path, required=True)
    j.add_argument("--calibration", type=Path, default=Path("/opt/leica/input/wide.dng"))
    j.add_argument("--modes", nargs="*", default=())
    j.add_argument("--all", action="store_true", help="every preview look, not just the defaults")
    n = sub.add_parser("analyze"); n.add_argument("out", type=Path); n.add_argument("--looks", type=Path, required=True)
    n.add_argument("--stock", type=Path, nargs="*", default=())
    a = p.parse_args()
    if a.cmd == "synth":
        run_synth(a)
    elif a.cmd == "jobs":
        run_jobs(a)
    else:
        mats = preview_matrices(a.looks)
        summary(analyze_synth(a.out, mats), analyze_jobs(a.out, mats, a.stock))


if __name__ == "__main__":
    main()

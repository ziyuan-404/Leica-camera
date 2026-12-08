"""Render a 17 Pro Max DNG through the unmodified AnyCam Leica engines."""

import argparse
import json
import os
import sys
from pathlib import Path
from time import perf_counter

import numpy as np
import tifffile
import torch


SOURCE = Path(__file__).resolve().parent
sys.path.insert(0, str(SOURCE.parent / "dcp"))
from compare import embedded_profile

LENSES = ((2.57, "ultrawide"), (6.62, "wide"), (21.77, "telephoto"))
PROFILES = {
    "m9": "M9 Digital Camera Adobe Standard.dcp",
    "m10r": "LEICA M10-R Adobe Standard.dcp",
    "m240p": "LEICA M (Typ 240) Adobe Standard.dcp",
    "fuji": "Fujifilm X100VI Adobe Standard.dcp",
    "oppo": "OPPO Find X9 Ultra wide camera 23mm f1.5 Adobe Standard.dcp",
    "x2d": "Hasselblad 100-20-Coated6 Adobe Standard.dcp",
    "film": None,
    "arri": None,
}
WHITE_AXES = ("whiteX", "whiteY", "whiteZ")
# Curated ARRI Look Library LogC3 looks bundled with the module (see build_settings.ARRI_LOOKS).
ARRI_LOOKS = ("1110", "2110", "2120", "2130", "3110", "3112", "3150", "3210", "3220", "3410",
              "4120", "5110", "5120", "5210", "6110", "6120", "6310", "6410", "7110", "7120", "8170", "9210")
# Xiaomi's pro-mode DNG matrices place this camera's own AWB neutrals about
# Duv +0.012..+0.019 above the Planckian locus (daylight and indoor LED alike).
# A DNG CameraCalibration on green moves them back toward the locus before the
# target engines estimate the scene light. Values per physical lens.
SOURCE_GREEN_CALIBRATION = {"wide": 1.05, "ultrawide": 1.05, "telephoto": 1.05}
# The M10-R camera-white path already lands near neutral without it and turns
# magenta with it (measured on 17 Pro Max keyboard / indoor frames).
UNCALIBRATED_MODES = {"m10r"}
# Target engines that run their own AWB may move away from the phone's scene
# white by at most this many stops per channel; larger jumps are estimation errors.
TARGET_AWB_LIMIT_EV = 0.25


# The three white-point axes are colour temperature (whiteX, warm +), tint (whiteY,
# green +) and exposure compensation (whiteZ). Stored in hundredths, -100..100.
EXPOSURE_EV_PER_UNIT = 2.0 / 100  # whiteZ = ±100 is ±2 EV


def target_white_gain(axes):
    """Target-side colour temperature and tint as linear RGB gains (exposure is separate).

    Must match the finder preview in AnyCamMomentSettings so the preview and the
    photo move by the same amount.
    """
    x, y, _ = np.asarray(axes, dtype=float) / 100
    return np.exp2([.55*x - .22*y, .45*y, -.55*x - .22*y])


def exposure_compensation(axes):
    return float(axes[2]) * EXPOSURE_EV_PER_UNIT


# The phone's AE leaves the RAW about 0.2..0.6 EV (high-contrast scenes: 2+ EV) under its
# own JPEG and lifts it back with ADRC / local tone mapping, which a DCP render does not have.
# Fitted on 13 saved 17 Pro Max shots (stock JPEG vs M9 render, median brightness; the
# engines' midtone slope turns 1 EV of scene lift into about 1.45 EV of output):
# lift = 0.05 + 1.3 * log2(0.065 / geometric-mean RAW green), within 0..0.8 EV, and never
# more than takes the 99.5th percentile to half of the RAW white level.
AUTO_EV_GREY, AUTO_EV_SLOPE, AUTO_EV_FLOOR, AUTO_EV_MAX = 0.065, 1.3, 0.05, 0.8
AUTO_EV_HIGHLIGHT = 0.5


def auto_exposure_lift(cam_rgb):
    green = np.asarray(cam_rgb[::8, ::8, 1], dtype=np.float32)
    geo = float(np.exp(np.log(np.clip(green, 1e-4, 1.0)).mean()))
    high = float(np.percentile(green, 99.5))
    lift = AUTO_EV_FLOOR + AUTO_EV_SLOPE * np.log2(AUTO_EV_GREY / geo)
    lift = min(lift, AUTO_EV_MAX, np.log2(AUTO_EV_HIGHLIGHT / max(high, 1e-4)))
    return max(0.0, float(lift)), geo, high


def white_shift(source, neutral, white):
    """Camera-space 3x3 that applies the white-point gains on linear sRGB primaries.

    The finder preview multiplies the same gains into its linear sRGB image. Applying them
    to each engine's own camera channels instead (M9 raw gains, Fuji ProPhoto, ...) let the
    engine's colour matrix amplify and rotate the cast, so photos with a white-point shift
    no longer matched the preview. Applied to the scene before the engine, after its AWB.
    """
    if np.allclose(white, 1.0):
        return None
    from anycam.core.color import PROPHOTO_TO_XYZ, SRGB_TO_XYZ, XYZ_D50, XYZ_D65, cat_bradford

    scene, _ = source.white_of_neutral(neutral)
    cam_to_pp, _, _ = source.to_scene_params(scene)
    to_srgb = np.linalg.inv(SRGB_TO_XYZ) @ cat_bradford(XYZ_D50, XYZ_D65) @ PROPHOTO_TO_XYZ @ cam_to_pp
    return (np.linalg.inv(to_srgb) @ np.diag(white) @ to_srgb).astype(np.float32)


def shifted(pixels, shift):
    if shift is None:
        return pixels
    flat = np.asarray(pixels, dtype=np.float32).reshape(-1, 3) @ shift.T
    return np.maximum(flat, 0.0, out=flat).reshape(np.shape(pixels))


def calibrated_profile(calibration, lens, mode=None):
    """Embedded 17 Pro Max matrices with the per-lens green CameraCalibration applied."""
    from anycam.core.dcp import DcpProfile

    profile = embedded_profile(calibration)
    if mode in UNCALIBRATED_MODES:
        return profile
    d = np.diag([1.0, SOURCE_GREEN_CALIBRATION[lens], 1.0])
    forward = None if profile.fm is None else [m @ np.linalg.inv(d) for m in profile.fm]
    return DcpProfile(name=profile.name + " +cc", cm=[d @ m for m in profile.cm], fm=forward,
                      hsm=profile.hsm, t1=profile.t1, t2=profile.t2, baseline_ev=profile.baseline_ev)


def anchor_target_awb(gain, scene_gain):
    """Keep a target AWB within TARGET_AWB_LIMIT_EV of the scene-following gain."""
    relative = np.log2(np.asarray(gain, float) / np.asarray(scene_gain, float))
    relative -= relative[1]
    limited = np.clip(relative, -TARGET_AWB_LIMIT_EV, TARGET_AWB_LIMIT_EV)
    note = "" if np.allclose(relative, limited) else f" awbLimited={relative[0]:+.2f}/{relative[2]:+.2f}EV"
    return np.asarray(scene_gain, float) * np.exp2(limited) * (np.asarray(gain, float)[1] / np.asarray(scene_gain, float)[1]), note


def physical_lens(raw):
    with tifffile.TiffFile(raw) as image:
        pages = image.pages
        exif = pages[0].tags.get(34665)
        focal = None if exif is None else exif.value.get("FocalLength")
    if isinstance(focal, tuple) and len(focal) == 2 and focal[1]:
        focal = focal[0] / focal[1]
    if not isinstance(focal, (int, float)):
        raise ValueError("The DNG must contain its recorded focal length")
    for mm, lens in LENSES:
        if abs(mm - focal) <= 0.06:
            return lens
    raise ValueError(f"No 17 Pro Max calibration for a {focal:g} mm lens")


NATIVE_LUT = Path(os.environ.get("ANYCAM_NATIVE_LUT", "/opt/leica/lib/liblut.so"))
_native_lut = None


def native_lut():
    """experiments/anycam/native/lutapply.c (freestanding aarch64), or None to use torch."""
    global _native_lut
    if _native_lut is None:
        _native_lut = False
        try:
            import ctypes

            lib = ctypes.CDLL(str(NATIVE_LUT))
            lib.lut_apply.restype = None
            lib.lut_apply.argtypes = [ctypes.c_void_p, ctypes.c_long, ctypes.c_void_p, ctypes.c_int,
                                      ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
            _native_lut = lib
        except OSError:
            pass
    return _native_lut or None


def apply_lut_native(lib, flat, samples, sharp, size):
    from concurrent.futures import ThreadPoolExecutor

    flat = np.ascontiguousarray(flat, dtype=np.float32)
    lut = np.ascontiguousarray(samples, dtype=np.float32)
    sharp = np.ascontiguousarray(sharp, dtype=np.uint8)
    result = np.empty_like(flat)
    risk = np.empty(len(flat), dtype=np.uint8)
    workers = max(1, torch.get_num_threads())
    bounds = np.linspace(0, len(flat), workers * 4 + 1).astype(np.int64)

    def run(span):
        lo, hi = span
        if hi > lo:
            lib.lut_apply(flat[lo:].ctypes.data, int(hi - lo), lut.ctypes.data, size, sharp.ctypes.data,
                          result[lo:].ctypes.data, risk[lo:].ctypes.data)

    with ThreadPoolExecutor(workers) as pool:
        list(pool.map(run, zip(bounds[:-1], bounds[1:])))
    return result, risk


def render_film_lut(cam_rgb, color_engine, size=81):
    """Evaluate a shot's color pipeline on a shadow-dense RGB grid, at full output size."""
    from torch.nn.functional import grid_sample

    axis = np.linspace(0, 1, size, dtype=np.float32) ** 2
    colors = np.stack(np.meshgrid(axis, axis, axis, indexing="ij"), axis=-1)
    samples = color_engine(colors.reshape(size, size * size, 3)).reshape(size, size, size, 3)
    corners = [samples[r:r + size - 1, g:g + size - 1, b:b + size - 1]
               for r in (0, 1) for g in (0, 1) for b in (0, 1)]
    low, high = corners[0].copy(), corners[0].copy()
    for corner in corners[1:]:
        np.minimum(low, corner, out=low)
        np.maximum(high, corner, out=high)
    sharp_cells = ((high - low).max(axis=-1) > 0.24).ravel()
    flat = cam_rgb.reshape(-1, 3)
    budget = 120_000
    lib = native_lut()
    if lib is not None:
        result, risk = apply_lut_native(lib, flat, samples, sharp_cells, size)
        indices = np.flatnonzero(risk)[:budget]
    else:
        lut = torch.from_numpy(np.ascontiguousarray(samples)).permute(3, 0, 1, 2).unsqueeze(0).contiguous()
        sharp = torch.from_numpy(sharp_cells)
        result = np.empty_like(flat, dtype=np.float32)
        refine = []
        with torch.inference_mode():
            for start in range(0, len(flat), 524_288):
                rgb = torch.from_numpy(flat[start:start + 524_288])
                coord = rgb.clamp(0, 1).sqrt()
                grid = (coord.flip(-1) * 2 - 1).view(1, 1, 1, -1, 3)
                sampled = grid_sample(lut, grid, mode="bilinear", padding_mode="border", align_corners=True)
                result[start:start + len(rgb)] = sampled.reshape(3, -1).T.numpy()
                if budget > 0:
                    cell = (coord * (size - 1)).to(torch.int64).clamp(max=size - 2)
                    risk = sharp[(cell[:, 0] * (size - 1) + cell[:, 1]) * (size - 1) + cell[:, 2]]
                    found = risk.nonzero().flatten().numpy()[:budget]
                    if len(found):
                        refine.append(found + start)
                        budget -= len(found)
        indices = np.concatenate(refine) if refine else np.empty(0, dtype=np.int64)
    if len(indices):
        result[indices] = color_engine(flat[indices].reshape(-1, 1, 3)).reshape(-1, 3)
    return result.reshape(cam_rgb.shape)


FUJI_INV_STEPS = 32


def fuji_snapped_cct(look, cct):
    """Snap the X100VI HueSatMap blend weight to 1/32 steps so its inverse table can be reused.

    The blend between the 2850K and 6500K tables moves by under 1/64 of their difference,
    far below what the 16-round inverse itself resolves.
    """
    hsm = look.get("hsm")
    if hsm is None or hsm["t1"] == hsm["t2"]:
        return cct
    a, b = 1.0 / hsm["t1"], 1.0 / hsm["t2"]
    w = float(np.clip((1.0 / (cct or 5000.0) - a) / (b - a), 0.0, 1.0))
    return 1.0 / (a + round(w * FUJI_INV_STEPS) / FUJI_INV_STEPS * (b - a))


def cache_fuji_inverse(fuji, cache_dir):
    """Keep AnyCam's X100VI inverse-HSM tables on disk.

    Building one takes 3-4 s on the phone, but it depends only on the blended HueSatMap,
    which fuji_snapped_cct limits to 33 variants: after the first shot at a colour
    temperature the table loads in milliseconds and the fast inverse replaces the
    per-sample 16-round inverse.
    """
    import hashlib

    build = getattr(fuji.build_fuji_inv_table, "__wrapped__", fuji.build_fuji_inv_table)

    def cached(table, *args, **kwargs):
        key = hashlib.sha1(table.detach().cpu().numpy().tobytes() + repr((args, sorted(kwargs.items()))).encode()).hexdigest()[:20]
        path = cache_dir / f"fuji-inv-{key}.pt"
        try:
            inv, rough = torch.load(path)
            return inv.to(table.device), rough.to(table.device)
        except Exception:
            pass
        inv, rough = build(table, *args, **kwargs)
        try:
            cache_dir.mkdir(parents=True, exist_ok=True)
            partial = path.with_suffix(f".{os.getpid()}.tmp")
            torch.save((inv.cpu(), rough.cpu()), partial)
            os.replace(partial, path)
        except OSError as error:
            print(f"FujiInverseCache write failed: {error}", flush=True)
        return inv, rough

    cached.__wrapped__ = build
    fuji.build_fuji_inv_table = cached


def stage_first_pass(module):
    """Route only the first map_pixels call of an engine (its per-pixel scene transform)
    through the shot LUT; later spatial passes run exactly at full resolution."""
    exact = module.map_pixels
    calls = []

    def staged(pixels, fn, dev, chunk):
        calls.append(fn)
        if len(calls) > 1:
            return exact(pixels, fn, dev, chunk)
        return render_film_lut(pixels, lambda c: exact(c, fn, dev, chunk), size=65)

    module.map_pixels = staged


def leica_color(args, frame, engine):
    if args.inline_nv12 and args.device == "cpu":
        return render_film_lut(frame.cam_rgb, engine, size=65)
    return engine(frame.cam_rgb)


def render_frame(args, source, frame, lens, start):
    from anycam.core.output import save_output
    from anycam.core.raw import orient_np
    from anycam.engines import m9, m10r
    from anycam.engines.m9_awb import Awb

    if not np.all(np.isfinite(frame.neutral)) or np.any(frame.neutral <= 0):
        raise ValueError("The DNG as-shot neutral is invalid")

    settings = dict(
        contrast=args.contrast, saturation=args.saturation, mono=args.mono,
        use_hsm=True, device=args.device, chunk_pixels=1_000_000,
    )
    white = target_white_gain(args.white_point)
    args.base_ev = float(getattr(args, "base_ev", args.ev))
    lift, geo, high = auto_exposure_lift(frame.cam_rgb) if args.auto_ev else (0.0, 0.0, 0.0)
    args.ev = args.base_ev + lift + exposure_compensation(args.white_point)
    if args.auto_ev:
        print(f"AutoExposure lift={lift:+.2f}EV geo={geo:.4f} p995={high:.3f}", flush=True)
    shift = white_shift(source, frame.neutral, white)
    if args.mode == "m9":
        look = m9.decode_m9_bin()
        exposure, bv = m9.exposure(frame, source, args.ev)
        wb = m9.solve_wb(
            frame.cam_rgb, source, frame.neutral, exposure, bv, args.wb or "camera",
            look, Awb(), iso=frame.iso, use_hsm=True, device=args.device,
        )
        adjustment = ""
        if wb["mode"] == "auto":
            scene_gain = m9.solve_wb(frame.cam_rgb, source, frame.neutral, exposure, bv, "camera",
                                     look, Awb(), iso=frame.iso, use_hsm=True, device=args.device)["gain"]
            wb["gain"], adjustment = anchor_target_awb(wb["gain"], scene_gain)
        result = leica_color(args, frame, lambda pixels: m9.render(shifted(pixels, shift), source, look, wb, exposure, **settings))
        wb_info = f"targetCCT={wb['cct']:.0f}K wb={wb['mode']} awbXY={wb['xy']}{adjustment}"
    elif args.mode == "m10r":
        look = m10r.decode_m10r_bin()
        exposure = m10r.exposure(frame, source, args.ev)
        wb = m10r.solve_wb(source, frame.neutral, args.wb or "camera", look)
        result = leica_color(args, frame, lambda pixels: m10r.render(shifted(pixels, shift), source, look, wb, exposure, **settings))
        wb_info = f"targetCCT={wb['cct_fw']:.0f}K wb={wb['mode']}"
    elif args.mode == "m240p":
        from anycam.engines import m240p

        look = m240p.decode_m240p_bin()
        exposure = m240p.exposure(frame, source, args.ev)
        wb = m240p.solve_wb(source, frame.neutral, args.wb or "camera", look,
                            cam_rgb=frame.cam_rgb, k_to_m240=exposure, bv=m240p.metered_bv(frame),
                            device=args.device)
        adjustment = ""
        if wb["mode"] == "auto":
            measured = m240p.solve_wb(source, frame.neutral, "camera", look)["gain"]
            wb["gain"], adjustment = anchor_target_awb(wb["gain"], measured)
        # The firmware's vivid table lifts saturation 1.5x at every luma; with hard per-channel
        # clipping saturated reds (wood, skin under warm light) flatten into a solid block.
        # Roll the push off near the gamut edge instead (the engine's soft knee).
        enhance = "soft" if args.film == "vivid" else "off"
        if args.film == "vivid" and not args.mono:
            # Vivid's table is a flat 1.5x down to black, while the firmware's own standard
            # curve fades saturation out in the shadows. Fade vivid's extra push the same way
            # so dim scenes do not turn into neon shadows; mid-tones and highlights keep 1.5x.
            lumisat = np.array(look["lumisat"], dtype=np.float64, copy=True)
            ramp = lumisat[2] / max(float(lumisat[2].max()), 1e-6)
            lumisat[5] = 1.0 + (lumisat[5] - 1.0) * ramp
            look = {**look, "lumisat": lumisat}
        result = leica_color(args, frame, lambda pixels: m240p.render(
            shifted(pixels, shift), source, look, wb, exposure, mode=args.film, enhance=enhance, **settings))
        wb_info = f"wb={wb['mode']} film={args.film}{adjustment}"
    elif args.mode == "fuji":
        from anycam.engines import fuji
        from anycam.engines.fuji_grain import apply_grain_gpu

        # AnyCam's Fuji front end projects a white-balanced source into ProPhoto
        # D50 before undoing the X100VI profile, using fixed D65 FM when present.
        scene, cct = source.white_of_neutral(frame.neutral)
        if source.fm is None:
            matrix, _, _ = source.to_scene_params(scene)
        else:
            matrix = fuji.FUJI_XYZ_TO_PROPHOTO @ source.fm[1] @ np.diag(1.0 / frame.neutral)
        matrix *= 2.0 ** (args.ev + source.baseline_ev + frame.raw_base_ev(raf_input_scale=False))
        if getattr(frame, "raf_dr_ev", None) is None:
            # Phone DNGs put 18% grey at ACR3 grey, not at the RAF grey the Fuji front end was
            # tuned on: apply the same 0.18/ACR3 scene normalisation as the Leica engines.
            # Without it every X100VI render came out ~0.9 EV darker than M9 on the same RAW.
            from anycam.core.raw import ACR3_GREY_IN
            matrix *= 0.18 / ACR3_GREY_IN
        cct = float(np.clip(cct, min(source.t1, source.t2), max(source.t1, source.t2)))
        look = fuji.load_film_look(args.film)
        lut_path = args.inline_nv12 and args.device == "cpu"
        if lut_path:
            cct = fuji_snapped_cct(look, cct)
            cache_fuji_inverse(fuji, Path(args.leica_profiles).parent / "cache")
        def film_color(pixels, exact_inverse=False):
            return fuji.render_image_gpu(
                shifted(pixels, shift), matrix, look, cct=cct, dr=args.dr, highlight=args.highlight,
                shadow=args.shadow, color_step=args.color, wb_r=args.wb_r, wb_b=args.wb_b,
                color_chrome=args.cce, color_chrome_blue=args.fxb, device=args.device,
                exact_inverse=exact_inverse,
            )

        if lut_path:
            # The table inverse (cached per colour temperature step) on a 65-point grid, as the
            # Leica engines use: about 3 s less per shot than the exact inverse on 81 points.
            result = render_film_lut(frame.cam_rgb, film_color, size=65)
        else:
            result = film_color(frame.cam_rgb)
        result = apply_grain_gpu(
            result, strength=args.grain, size=args.grain_size, is_acros=args.film.startswith("acros"),
            seed=0, resolution_invariant=True, device=args.device,
        )
        wb_info = f"film={args.film} dr={args.dr} wbShift={args.wb_r:+d}/{args.wb_b:+d}"
    elif args.mode == "oppo":
        from anycam.engines import oppo

        look = oppo.decode_oppo_bin()
        exposure = oppo.exposure(frame, source, look, args.ev)
        wb = oppo.solve_wb(source, frame.neutral, args.wb or "camera", look)
        lmt_mode = "auto" if args.lmt == "auto" else int(args.lmt)
        if args.inline_nv12 and args.device == "cpu":
            # The OPPO pipeline is spatial (scene LMT statistics and local HDR tone mapping):
            # only its per-pixel front stage goes through the shot LUT.
            stage_first_pass(oppo)
        def oppo_color(pixels):
            rendered, _, _ = oppo.render(
                shifted(pixels, shift), source, look, wb, exposure, flip=0, lux=200.0,
                look_name=args.look, lmt_mode=lmt_mode,
                tone=float(args.tone), saturation=float(args.saturation),
                warmth=float(args.warmth), tint=float(args.tint),
                display="sdr", out_space="srgb", use_hsm=True,
                device=args.device, chunk_pixels=1_000_000,
            )
            return rendered
        result = oppo_color(frame.cam_rgb)
        wb_info = f"look={args.look} lmt={args.lmt} wb={wb['mode']}"
    elif args.mode == "x2d":
        from anycam.engines import x2d

        look = x2d.decode_x2d_bin()
        exposure = x2d.exposure(frame, source, args.ev)
        wb = x2d.solve_wb(source, frame.neutral, look, wb_spec="camera",
                          wb_temp=float(args.wb_temp), wb_tint=float(args.wb_tint))
        result = leica_color(args, frame, lambda pixels: x2d.render(
            shifted(pixels, shift), source, look, wb, exposure, look_name=args.look, display="sdr",
            use_hsm=True, out_space="srgb", device=args.device, chunk_pixels=1_000_000))
        wb_info = f"look={args.look} phocus={wb['cct_phocus']:.0f}K trim={args.wb_temp:+d}K/{args.wb_tint:+d}"
    elif args.mode == "film":
        from anycam.engines import film
        from anycam.engines.film_model import FilmOptions

        k_scene, pp_clip = film.exposure(frame, source, args.ev)
        neutral = frame.neutral
        from anycam.engines.film import load_catalog

        stock = next(f for f in load_catalog() if f["id"] == args.film)
        # Push/pull only where the stock has a measured development condition.
        push = float(args.push) if args.push in stock.get("pushes", []) else 0.0
        options = FilmOptions(film=args.film, medium=args.medium, push=push,
                              expired_years=float(args.expired), filter_id="" if args.filter == "none" else args.filter)
        if args.inline_nv12 and args.device == "cpu":
            # Halation and grain are spatial; only the scene transform goes through the shot LUT.
            stage_first_pass(film)
        result, info = film.render(
            shifted(frame.cam_rgb, shift), source, neutral, k_scene, pp_clip, options, flip=0,
            grain=args.grain, halation=args.halation, frame_size="135", grain_seed=0,
            use_hsm=True, cache_lattice=True, out_space="srgb", device=args.device,
            chunk_pixels=1_000_000)
        wb_info = f"film={info['stock']} medium={args.medium} cct={info['cct']:.0f}K"
    else:
        from anycam.engines import arri

        root = arri.arri_dir(Path(os.environ.get("ANYCAM_ARRI_DIR") or (args.leica_profiles.parent / "arri")))
        look = None if args.look == "none" else arri.find_look(root, args.look)
        exposure = arri.exposure(frame, source, args.ev)
        neutral = frame.neutral

        def arri_color(pixels):
            rendered, _ = arri.render(
                shifted(pixels, shift), source, neutral, exposure, look=look,
                display="sdr", root=root, use_hsm=True, out_space="srgb",
                device=args.device,
            )
            return rendered
        result = leica_color(args, frame, arri_color)
        wb_info = f"look={args.look}"

    if not np.isfinite(result).all():
        raise ValueError("AnyCam returned non-finite pixels")
    result = orient_np(result, frame.flip)
    size = getattr(args, "output_size", None)
    if size is not None and (result.shape[1], result.shape[0]) != size:
        result = resize_rgb(result, size)
    if args.inline_nv12:
        save_nv12(result, args.output)
    else:
        save_output(result, args.output)
    width, height = result.shape[1], result.shape[0]
    print(f"AnyCam {args.mode} {lens} {width}x{height} {wb_info} "
          f"whitePoint={','.join(map(str, args.white_point))} "
          f"calibration=dng-embedded duration={perf_counter() - start:.2f}s", flush=True)


def render_dng(args):
    from anycam.core.raw import load_raw

    start = perf_counter()
    lens = physical_lens(args.raw)
    source = calibrated_profile(args.raw, lens, args.mode)
    frame = load_raw(args.raw, half_size=args.half_size)
    render_frame(args, source, frame, lens, start)


def add_render_options(parser, required_mode=True):
    parser.add_argument("--mode", choices=PROFILES, required=required_mode)
    parser.add_argument("--leica-profiles", type=Path, required=True)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--half-size", action="store_true")
    parser.add_argument("--wb")
    parser.add_argument("--ev", type=float, default=0.0)
    parser.add_argument("--no-auto-ev", dest="auto_ev", action="store_false",
                        help="Render at the RAW exposure without the stock-matching lift")
    parser.add_argument("--contrast", type=int, default=0)
    parser.add_argument("--saturation", type=int, default=0)
    parser.add_argument("--mono", action="store_true")
    parser.add_argument("--settings", type=Path, help="Per-shot simulation settings from the camera")
    parser.add_argument("--inline-nv12", action="store_true", help=argparse.SUPPRESS)


def prepare_output(parser, args):
    extensions = (".nv12",) if args.inline_nv12 else (".jpeg", ".jpg")
    if args.output.suffix.lower() not in extensions or args.output.exists() or not 1 <= args.threads <= 8:
        parser.error("Use a new output file and between 1 and 8 threads")
    configure_simulation(parser, args)
    target = PROFILES[args.mode]
    if target is not None and not (args.leica_profiles / target).is_file():
        if not args.inline_nv12:
            parser.error(f"Missing target profile {target}")
        print(f"SettingsWarning missing target profile {target}; the render will retry", flush=True)
    if args.mode == "arri" and not args.inline_nv12:
        from anycam.engines import arri

        root = arri.arri_dir(Path(os.environ.get("ANYCAM_ARRI_DIR") or (args.leica_profiles.parent / "arri")))
        if True:
            if not (root / "LUTs").is_dir():
                parser.error(f"Missing ARRI LUTs directory in {root}")
            if args.look != "none":
                arri.find_look(root, args.look)
    os.environ["ANYCAM_ADOBE_DIR"] = str(args.leica_profiles.resolve())
    torch.set_num_threads(args.threads)


def resize_rgb(result, size):
    """Bicubic resize of an (H, W, 3) image to size=(width, height)."""
    from torch.nn.functional import interpolate

    width, height = size
    with torch.inference_mode():
        t = torch.from_numpy(np.ascontiguousarray(result, dtype=np.float32)).permute(2, 0, 1).unsqueeze(0)
        t = interpolate(t, size=(height, width), mode="bicubic", align_corners=False).clamp_(0, 1)
        return t[0].permute(1, 2, 0).numpy()


def save_nv12(result, path):
    """Use the same full-range YUV layout as the guarded native StyleTrans trial."""
    height, width = result.shape[:2]
    if height % 2 or width % 2:
        raise ValueError("NV12 requires an even image size")
    y = np.empty((height, width), dtype=np.uint8)
    uv = np.empty((height // 2, width), dtype=np.uint8)
    for row in range(0, height, 64):
        r, g, b = np.moveaxis(np.rint(np.clip(result[row:row + 64], 0, 1) * 255).astype(np.int32), -1, 0)
        y[row:row + r.shape[0]] = (77 * r + 150 * g + 29 * b + 128) // 256
        def chroma(channel):
            blocks = channel.reshape(channel.shape[0] // 2, 2, width // 2, 2)
            return np.clip((blocks.sum(axis=(1, 3)) + 131584) // 1024, 0, 255)
        uv[row // 2:(row + r.shape[0]) // 2, 0::2] = chroma(-43 * r - 85 * g + 128 * b)
        uv[row // 2:(row + r.shape[0]) // 2, 1::2] = chroma(128 * r - 107 * g - 21 * b)
    pending = path.with_suffix(".pending")
    with pending.open("wb") as stream:
        y.tofile(stream)
        uv.tofile(stream)
    pending.replace(path)


def configure_simulation(parser, args):
    from anycam.engines.fuji import X100VI_FILMS

    values = {} if args.settings is None else json.loads(args.settings.read_text(encoding="utf-8"))
    if not isinstance(values, dict):
        parser.error("Invalid simulation settings")
    # A camera shot must never be lost to a settings mismatch: in the camera (inline) path
    # invalid entries are dropped with a warning and the look's default is used instead.
    lenient = bool(getattr(args, "inline_nv12", False))

    def reject(message):
        if not lenient:
            parser.error(message)
        print(f"SettingsWarning {message}", flush=True)

    axes = []
    for axis in WHITE_AXES:
        value = values.pop(axis, 0)
        if type(value) is not int or not -100 <= value <= 100:
            reject(f"White point {axis} must be an integer between -100 and 100, got {value!r}")
            value = 0
        axes.append(value)
    args.white_point = tuple(axes)
    if args.mode == "fuji":
        options = {
            "film": tuple(X100VI_FILMS), "dr": (100, 200),
            "highlight": tuple(i / 2 for i in range(-4, 9)), "shadow": tuple(i / 2 for i in range(-4, 9)),
            "color": tuple(range(-4, 5)), "wb_r": tuple(range(-9, 10)), "wb_b": tuple(range(-9, 10)),
            "cce": (0, 1, 2), "fxb": (0, 1, 2), "grain": ("off", "weak", "strong"),
            "grain_size": ("small", "large"),
        }
        defaults = {"film": "provia", "dr": 100, "grain": "off", "grain_size": "small"}
    elif args.mode == "oppo":
        sliders = tuple(range(-100, 101, 10))
        options = {
            "look": ("x9u", "x8u", "x7u"),
            "lmt": ("auto", "0", "1", "2", "3", "4", "5"),
            "tone": sliders,
            "saturation": sliders,
            "warmth": sliders,
            "tint": sliders,
            "wb": ("camera", "5500K", "6500K", "3200K"),
        }
        defaults = {"look": "x9u", "lmt": "auto", "wb": "camera"}
    elif args.mode == "arri":
        options = {"look": ("none",) + ARRI_LOOKS}
        defaults = {"look": "none"}
    elif args.mode == "x2d":
        options = {
            "look": ("standard", "saturated", "extra_contrast", "lighten", "old_standard", "reproduction"),
            "wb_temp": tuple(range(-800, 801, 100)),
            "wb_tint": tuple(range(-50, 51, 10)),
        }
        defaults = {"look": "standard"}
    elif args.mode == "film":
        from anycam.engines.film import load_catalog

        options = {
            "film": tuple(f["id"] for f in load_catalog()),
            "medium": ("print", "digital-reference", "negative"),
            "push": (0, 1, 2),
            "expired": (0, 5, 10, 20),
            "filter": ("none", "yellow-8", "orange-21", "red-25", "80a", "85b"),
            "grain": (False, True),
            "halation": (False, True),
        }
        # Grain costs ~14 s on the phone; halation is cheap enough to keep on by default.
        defaults = {"film": "portra400", "medium": "print", "filter": "none", "grain": False, "halation": True}
    else:
        steps = (-1, 0, 1) if args.mode == "m10r" else (-2, -1, 0, 1, 2)
        options = {"contrast": steps, "saturation": steps, "mono": (False, True)}
        if args.mode != "m10r":
            options["wb"] = ("auto", "camera")
        if args.mode == "m240p":
            options["film"] = ("standard", "vivid", "natural")
        defaults = {"film": "standard"}
    if unknown := values.keys() - options.keys():
        reject(f"Unsupported settings for {args.mode}: {', '.join(sorted(unknown))}")
        for key in unknown:
            values.pop(key)
    for key, choices in options.items():
        boolean = set(choices) == {False, True} and all(type(c) is bool for c in choices)
        if key in values and (values[key] not in choices or (type(values[key]) is bool) != boolean):
            reject(f"Invalid {args.mode} setting {key}: {values[key]!r}")
            values.pop(key)
        if key in values or not hasattr(args, key):
            setattr(args, key, values.get(key, defaults.get(key, 0)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    add_render_options(parser)
    args = parser.parse_args()
    if args.raw.suffix.lower() != ".dng":
        parser.error("Use a source DNG")
    prepare_output(parser, args)
    render_dng(args)


if __name__ == "__main__":
    main()

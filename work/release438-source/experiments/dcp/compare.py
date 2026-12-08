"""Replay 17 Ultra M9 and AnyCam independently from the same camera RAW."""

import argparse
import os
from pathlib import Path
import subprocess
import sys
from time import perf_counter


WORKTREE = Path(__file__).resolve().parents[4]
LAB = WORKTREE / "build/dcp"
UPSTREAM = {
    "OffLineM9": "89bb0617cddd2b5c4f54cdae9948f8f65cb8790c",
    "AnyCam": "79c63d6e275ecd8a82b5322c9e90dc222b07c439",
}
TARGET_LENSES = {"main": "Wide", "tele": "Telephoto"}


def use_checkout(name):
    checkout = LAB / name
    head = subprocess.check_output(["git", "-C", str(checkout), "rev-parse", "HEAD"], text=True)
    if head.strip() != UPSTREAM[name]:
        raise ValueError(f"Expected {name} commit {UPSTREAM[name]}, got {head.strip()}")
    sys.path.insert(0, str(checkout))


def embedded_profile(raw_path):
    """Use the raw camera's DNG matrices when its Adobe Standard profile is unavailable."""
    import numpy as np
    import tifffile
    from anycam.core.color import ILLUM_T
    from anycam.core.dcp import DcpProfile

    def matrix(tags, code):
        values = np.asarray(tags[code].value, dtype=np.float64)
        if values.shape != (18,) or np.any(values[1::2] == 0):
            raise ValueError(f"Invalid 3x3 matrix in DNG tag {code}")
        result = (values[0::2] / values[1::2]).reshape(3, 3)
        if not np.all(np.isfinite(result)) or np.linalg.cond(result) > 1000:
            raise ValueError(f"Ill-conditioned 3x3 matrix in DNG tag {code}")
        return result

    with tifffile.TiffFile(raw_path) as tiff:
        tags = tiff.pages[0].tags
        if 50721 not in tags or 50728 not in tags:
            raise ValueError("The source DNG must contain ColorMatrix1 and AsShotNeutral")
        cm1 = matrix(tags, 50721)
        cm2 = matrix(tags, 50722) if 50722 in tags else cm1
        if 50778 not in tags or (50722 in tags and 50779 not in tags):
            raise ValueError("The source DNG is missing a calibration illuminant")
        first = tags[50778].value
        second = tags[50779].value if 50722 in tags else first
        if first not in ILLUM_T or second not in ILLUM_T:
            raise ValueError(f"Unsupported DNG calibration illuminants: {first}, {second}")
        forward = None
        if 50964 in tags and (50722 not in tags or 50965 in tags):
            fm1 = matrix(tags, 50964)
            forward = [fm1, matrix(tags, 50965) if 50722 in tags else fm1]
        return DcpProfile(name=f"Embedded matrices ({raw_path.name})", cm=[cm1, cm2], fm=forward,
                          t1=ILLUM_T[first], t2=ILLUM_T[second])


def render_native_model(args, device):
    use_checkout("OffLineM9")
    from m9 import frontend, gainmap, styletrans, uhdr
    from m9.leicafilter import LeicaFilter
    from m9.render import _tele_zoom

    os.environ["M9_BACKEND"] = "torch"
    os.environ["M9_DEVICE"] = device
    model = styletrans.load()
    if model is None:
        raise RuntimeError("StyleTrans weights are missing. Variant A requires StyleTrans and colorfix.")
    filt = LeicaFilter()
    zoom = args.zoom if args.zoom is not None else (1.0 if args.lens == "main" else _tele_zoom(str(args.raw)))
    source = str(args.source_dcp) if args.source_dcp else "none"
    target_dcp = args.target_dir / f"Xiaomi 17 Ultra Rear {TARGET_LENSES[args.lens]} Camera Adobe Standard.dcp"
    if not target_dcp.is_file():
        raise FileNotFoundError(target_dcp)

    for label, target in (("A0_relative_cc", "none"), ("A1_17U_dcp", str(target_dcp))):
        started = perf_counter()
        fe = frontend.b2y(str(args.raw), lux_index=args.lux_index, cct=args.cct,
                          ev=args.ev, half=args.half, camera=args.lens, zoom=zoom,
                          source_dcp=source, target_dcp=target)
        if fe.native_sensor != (target != "none"):
            raise RuntimeError(f"Unexpected target sensor path for {label}")
        styled = model.run_u8(fe.rgb, fe.lux_index, fe.cct)
        output = filt(styled, fe.lux_index, fe.cct, zoom=zoom, scene="common",
                      style_trans_on=True, to_p3_u8=True)
        path = args.output / f"{label}.jpg"
        if args.hdr:
            gm = gainmap.make(fe, args.ev)
            uhdr.write(str(path), output, gm, is_p3_u8=True)
        else:
            path.write_bytes(uhdr.encode_p3_jpeg(output, 95, is_p3_u8=True))
        print(f"{label}: {output.shape[1]}×{output.shape[0]} {device} "
              f"CCT={fe.cct:.0f} K, lux={fe.lux_index:.0f}, short={fe.ae.exp_short:.3f}, "
              f"ADRC={fe.ae.adrc_gain:.3f}, StyleTrans={styletrans.choose_model(fe.lux_index, fe.cct)}, "
              f"HDR={args.hdr}, {perf_counter() - started:.1f} s → {path}", flush=True)


def render_anycam(args, device):
    use_checkout("AnyCam")
    import numpy as np
    from anycam.core.dcp import DcpProfile
    from anycam.core.output import save_output
    from anycam.core.raw import load_raw, orient_np
    from anycam.engines import m9, m10r
    from anycam.engines.m9_awb import Awb

    source = DcpProfile(args.source_dcp) if args.source_dcp else embedded_profile(args.raw)
    frame = load_raw(args.raw, half_size=args.half)
    if not np.all(np.isfinite(frame.neutral)) or np.any(frame.neutral <= 0):
        raise ValueError("Invalid source RAW white-balance metadata")
    for name in args.anycam_engine:
        started = perf_counter()
        if name == "m9":
            look = m9.decode_m9_bin(dcp_hint=args.source_dcp)
            target = look["profile"]
            use_hsm = source.hsm is not None and target.hsm is not None
            gain, bv = m9.exposure(frame, source, args.ev)
            wb = m9.solve_wb(frame.cam_rgb, source, frame.neutral, gain, bv, args.m9_wb,
                             look, Awb(), iso=frame.iso, use_hsm=use_hsm, device=device)
            image = m9.render(frame.cam_rgb, source, look, wb, gain, use_hsm=use_hsm,
                              out_space="srgb", device=device)
            cct = wb["cct"]
        else:
            look = m10r.decode_m10r_bin(dcp_hint=args.source_dcp)
            target = look["adobe_profile"]
            use_hsm = source.hsm is not None and target.hsm is not None
            gain = m10r.exposure(frame, source, args.ev)
            wb = m10r.solve_wb(source, frame.neutral, args.m10r_wb, look)
            image = m10r.render(frame.cam_rgb, source, look, wb, gain, use_hsm=use_hsm,
                                out_space="srgb", device=device)
            cct = wb["cct_fw"]
        path = args.output / f"B_AnyCam_{name}.jpg"
        output = orient_np(image, frame.flip)
        save_output(output, path)
        print(f"AnyCam {name}: {output.shape[1]}×{output.shape[0]} {device} "
              f"WB={wb['mode']}, CCT={cct:.0f} K, exposure={gain:.3f}, HSM={use_hsm}, "
              f"{perf_counter() - started:.1f} s → {path}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--variant", choices=("a", "b", "both"), default="both")
    parser.add_argument("--source-dcp", type=Path)
    parser.add_argument("--target-dir", type=Path, default=WORKTREE.parent / "Adobe DCP")
    parser.add_argument("--lens", choices=TARGET_LENSES, default="main")
    parser.add_argument("--zoom", type=float)
    parser.add_argument("--lux-index", type=float)
    parser.add_argument("--cct", type=float)
    parser.add_argument("--ev", type=float, default=0.0)
    parser.add_argument("--device", choices=("auto", "cpu", "cuda"), default="auto")
    parser.add_argument("--half", action="store_true")
    parser.add_argument("--hdr", action="store_true", help="Also encode a gain map for variant A")
    parser.add_argument("--anycam-engine", choices=("m9", "m10r"), nargs="+", default=("m9", "m10r"))
    parser.add_argument("--m9-wb", default="auto")
    parser.add_argument("--m10r-wb", default="camera")
    args = parser.parse_args()
    if not args.raw.is_file() or args.raw.suffix.lower() != ".dng":
        parser.error("The input must be an existing DNG file")
    if args.source_dcp is not None and not args.source_dcp.is_file():
        parser.error("--source-dcp must point to an existing profile for the physical source lens")

    if args.device == "cpu":
        # OffLineM9 also uses CUDA in its front end and JPEG stages when CUDA is visible.
        os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
    import torch

    cuda_available = torch.cuda.is_available()
    if args.device == "cuda" and not cuda_available:
        parser.error("CUDA was requested but this PyTorch installation has no usable CUDA backend")
    device = "cuda" if args.device == "cuda" or (args.device == "auto" and cuda_available) else "cpu"
    if device == "cpu":
        torch.set_num_threads(min(8, os.cpu_count() or 1))
    args.output.mkdir(parents=True, exist_ok=True)
    print(f"RAW: {args.raw}, source calibration: {args.source_dcp or 'embedded DNG matrices'}", flush=True)
    if args.variant in ("a", "both"):
        render_native_model(args, device)
    if args.variant in ("b", "both"):
        render_anycam(args, device)


if __name__ == "__main__":
    main()

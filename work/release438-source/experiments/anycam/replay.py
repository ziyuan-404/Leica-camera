"""Replay one explicitly captured camera RAW16 through AnyCam on the phone."""

import argparse
import hashlib
import json
import math
import struct
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter, sleep
from xml.etree import ElementTree

import numpy as np
import tifffile
from PIL import Image

from render import add_render_options, calibrated_profile, physical_lens, prepare_output, render_frame


ORIENTATIONS = {0: 1, 90: 6, 180: 3, 270: 8}
SENSOR_LENSES = {"ultra": "ultrawide", "main": "wide", "tele": "telephoto"}
SENSOR_FOCAL = {"ultra": 2.57, "main": 6.62, "tele": 21.77}
STYLE_LENSES = {"Wide": "wide", "Ultrawide": "ultrawide", "Telephoto": "telephoto"}
# Zoom ratio at which each 17 Pro Max lens delivers its full field of view.
LENS_BASE_ZOOM = {"ultrawide": 0.6, "wide": 1.0, "telephoto": 5.0}
DNG_NEUTRAL_DENOMINATOR = 100_000


def varint(data, offset):
    value = 0
    for shift in range(0, 70, 7):
        byte = data[offset]
        offset += 1
        value |= (byte & 127) << shift
        if byte < 128:
            return value, offset
    raise ValueError("Invalid protobuf varint")


def message(data):
    fields = {}
    offset = 0
    while offset < len(data):
        tag, offset = varint(data, offset)
        wire = tag & 7
        if wire == 0:
            value, offset = varint(data, offset)
        elif wire == 5:
            value, = struct.unpack_from("<f", data, offset)
            offset += 4
        elif wire == 1:
            value = None
            offset += 8
        elif wire == 2:
            length, offset = varint(data, offset)
            value = data[offset:offset + length]
            offset += length
        else:
            raise ValueError(f"Unknown protobuf wire type {wire}")
        if offset > len(data):
            raise ValueError("Truncated Leica metadata")
        fields[tag >> 3] = value
    return fields


def jpeg_metadata(path):
    size = path.stat().st_size
    with path.open("rb") as stream:
        head = stream.read(1024 * 1024)
        start = head.index(b"<x:xmpmeta")
        end_tag = b"</x:xmpmeta>"
        end = head.index(end_tag, start) + len(end_tag)
        entries = {}
        for node in ElementTree.fromstring(head[start:end]).iter():
            fields = {k.rsplit("}", 1)[-1]: v for k, v in node.attrib.items()}
            if fields.get("OffsetType") == "EOF" and "name" in fields:
                entries[fields["name"]] = fields
        entry = entries["Legend.M9.meta"]
        length = int(entry["length"])
        offset = size - int(entry["Offset"])
        if not (0 < length <= 1048576 and end <= offset <= size - length):
            raise ValueError("Invalid Leica metadata extent")
        stream.seek(offset)
        encoded = stream.read(length)
    span = int(entry["SHA_length"])
    if not 0 < span <= length or hashlib.sha256(encoded[:span]).hexdigest() != entry["SHA"]:
        raise ValueError("Leica metadata does not match the capture")
    meta = message(encoded)
    if meta.get(1, b"").rstrip(b"\0").decode() != path.name:
        raise ValueError("JPEG name does not match the embedded capture identifier")
    with Image.open(path) as image:
        exif = image.getexif()
        details = exif.get_ifd(34665)
        iso = details.get(34855)
        aperture = details.get(33437)
        shutter = details.get(33434)
        ev100 = math.log2(float(aperture) ** 2 / float(shutter)) if aperture and shutter else None
        marker = exif.get(270)
    mode = "m10r" if marker == "LeicaFlavor/MomentStyle/M10R/1" else "m9"
    return meta, ORIENTATIONS[int(entries["Legend.M9"]["Orient"])], mode, iso, ev100


def recorded_awb_neutral(meta):
    # Legend.M9.meta field 3 is the AISP AWB gain recorded with the JPEG.
    # It is a trial estimate of the scene white; the capture does not expose pre-style AWB here.
    encoded = meta.get(3)
    if not isinstance(encoded, bytes):
        return None
    try:
        fields = message(encoded)
        return neutral_from_gains([fields[i] for i in (1, 2, 3)])
    except (IndexError, KeyError, TypeError, ValueError, struct.error):
        return None


def neutral_from_gains(values):
    gains = np.asarray(values, dtype=np.float64)
    if gains.shape != (3,) or not np.all(np.isfinite(gains)) or np.any(gains <= 0):
        return None
    neutral = gains[1] / gains
    numerators = np.rint(neutral * DNG_NEUTRAL_DENOMINATOR)
    if np.any(numerators < 1) or np.any(numerators > 0xFFFFFFFF):
        return None
    return neutral


def camera2_neutral(result_path, capture, jpeg_path):
    try:
        result = json.loads(result_path.read_text(encoding="utf-8"))
        shutter = jpeg_path.stat().st_mtime_ns // 1_000_000
        if (result["awbMode"] != 1 or abs(result["focalMm"] - SENSOR_FOCAL[capture["sensor"]]) > 0.06
                or not -250 <= result["requestAtMs"] - shutter <= 1500
                or not 0 <= capture["packedAtMs"] - result["resultAtMs"] <= 20_000):
            return None
        neutral = neutral_from_gains(result["gains"])
        if neutral is None or np.allclose(neutral, 1, atol=0.001):
            return None
        return neutral
    except (OSError, KeyError, TypeError, ValueError):
        return None


def pre_style_neutral(capture, result):
    expected = str(result["frameNumber"])
    entries = [row for row in capture.get("preStyleAwb", []) if row["request"] == expected]
    primary = [row for row in entries if row.get("source") == "sensor-awb"]
    entries = primary or entries
    if len(entries) != 1:
        frames = capture.get("preStyleAwb", [])
        newest = sorted({int(row["request"]) for row in frames if row.get("request", "").isdigit()})[-8:]
        raise ValueError(f"Cannot bind pre-style AWB to frame {expected}; latest AWB frame IDs: {newest}")
    row = entries[0]
    neutral = neutral_from_gains(row["gains"])
    if neutral is None or np.allclose(neutral, 1, atol=0.001):
        raise ValueError("Invalid pre-style AWB gains")
    print(f"PreStyleAwb request={expected} camera={row['camera']} estimate={row['source']} cct={row['cct']}K", flush=True)
    return neutral


def inline_scene_neutral(capture, result, style, raw=None):
    """Scene white for an inline frame. Never fails: the chain ends in a RAW estimate."""
    try:
        neutral = pre_style_neutral(capture, {"frameNumber": style["frame"]})
        return neutral, "native-pre-style-awb"
    except (ValueError, KeyError, TypeError):
        pass
    # RawPack, StyleTrans and Camera2 can number the same exposure differently.
    # The app records the sensor AWB on the TotalCaptureResult for this exact still request.
    if result.get("source") == "qcom-awb-frame-control" and 0 <= result.get("resultAtMs", -1) - result.get("requestAtMs", 0) <= 30_000:
        neutral = neutral_from_gains(result.get("gains"))
        if neutral is not None and not np.allclose(neutral, 1, atol=0.001):
            return neutral, "qcom-still-capture-awb"
    if raw is not None:
        return raw_neutral(raw, capture), "raw-bright-grey-estimate"
    raise ValueError("No scene white available")


def raw_neutral(raw, capture):
    """White estimate from the RAW: mean of bright, unclipped, near-grey 2x2 cells."""
    bayer = capture["bayer"]
    black = np.asarray(capture["black"], dtype=np.float32)
    white = float(capture["white"][0])
    planes = {}
    for i, (dy, dx) in enumerate(((0, 0), (0, 1), (1, 0), (1, 1))):
        planes.setdefault(bayer[i], []).append(raw[dy::8, dx::8].astype(np.float32) - black[i])
    r, b = planes["R"][0], planes["B"][0]
    g = (planes["G"][0] + planes["G"][1]) / 2
    peak = np.maximum(np.maximum(r, g), b)
    ok = (peak < (white - black.max()) * .92) & (g > 0) & (r > 0) & (b > 0)
    if ok.sum() < 1000:
        return np.array([.5, 1.0, .55])
    lum = np.where(ok, g, 0)
    bright = ok & (lum >= np.percentile(lum[ok], 85))
    rg, bg = r[bright] / g[bright], b[bright] / g[bright]
    # Keep the cells nearest the median chromaticity (grey-ish surfaces).
    d = np.abs(np.log(rg / np.median(rg))) + np.abs(np.log(bg / np.median(bg)))
    keep = d <= np.percentile(d, 50)
    return np.array([float(np.mean(rg[keep])), 1.0, float(np.mean(bg[keep]))])


def select_scene_neutral(meta, source, cct_only, scene_neutral=None, use_recorded_gains=True):
    from anycam.core.color import white_xyz_from_cct_duv

    if not cct_only and scene_neutral is not None:
        return scene_neutral, "camera2-capture-result"
    if not cct_only and use_recorded_gains:
        neutral = recorded_awb_neutral(meta)
        if neutral is not None:
            return neutral, "aisp-jpeg-gains"

    cct = meta.get(19)
    if not isinstance(cct, (int, float)) or not 1800 <= cct <= 15000:
        raise ValueError(f"No usable scene white in capture metadata (CCT {cct!r})")
    neutral, _ = source.neutral_of_white(white_xyz_from_cct_duv(cct, 0))
    return neutral, "cct-only" if cct_only else "cct-fallback"


def temporary_dng(path, raw, capture, orientation, neutral):
    bayer = capture["bayer"]
    pattern = tuple("RGB".index(c) for c in bayer)
    black = tuple(int(v) for v in capture["black"])
    white = tuple(int(v) for v in capture["white"])
    if bayer not in ("RGGB", "GRBG", "BGGR", "GBRG") or len(black) != 4 or len(set(white)) != 1:
        raise ValueError("Unsupported RAW channel layout")
    # LibRaw only needs calibrated black/white levels, a Bayer pattern and neutral to demosaic.
    fractions = tuple(component for val in neutral for component in
                      (int(round(val * DNG_NEUTRAL_DENOMINATOR)), DNG_NEUTRAL_DENOMINATOR))
    tags = [
        (274, "H", 1, orientation, False),
        (33421, "H", 2, (2, 2), False),
        (33422, "B", 4, pattern, False),
        (50706, "B", 4, (1, 4, 0, 0), False),
        (50707, "B", 4, (1, 1, 0, 0), False),
        (50708, "s", 0, "Xiaomi 17 Pro Max", False),
        (50713, "H", 2, (2, 2), False),
        (50714, "H", 4, black, False),
        (50717, "I", 1, white[0], False),
        (50728, "2I", 3, fractions, False),
    ]
    tifffile.imwrite(path, raw, photometric="cfa", metadata=None, extratags=tags)


def main():
    from anycam.core.color import cct_duv
    from anycam.core.raw import load_raw

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("capture_json", type=Path)
    parser.add_argument("camera_jpeg", type=Path)
    parser.add_argument("calibration", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--cct-only", action="store_true", help="Use the old CCT-only scene white for comparison")
    parser.add_argument("--scene-result", type=Path, help="Use capture-result gains with scene CCT as fallback")
    parser.add_argument("--style-frame", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--inputs-ready", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--render-lock", type=Path, help=argparse.SUPPRESS)
    add_render_options(parser, required_mode=False)
    args = parser.parse_args()
    if args.inputs_ready is not None:
        deadline = perf_counter() + 32
        while not args.inputs_ready.exists():
            if perf_counter() >= deadline:
                raise ValueError("The camera did not deliver the RAW, scene and StyleTrans metadata")
            sleep(.025)
    start = perf_counter()
    capture = json.loads(args.capture_json.read_text(encoding="utf-8"))
    result = None
    if args.inline_nv12:
        result = json.loads(args.camera_jpeg.read_text(encoding="utf-8"))
        if args.mode is None or args.settings is None:
            parser.error("The native model requires a selected simulation and settings")
        if capture.get("sensor") not in SENSOR_LENSES:
            raise ValueError(f"Unsupported RAW sensor {capture.get('sensor')!r}")
        # Logical capture results can keep the main lens focal length after a lens switch;
        # the StyleTrans metadata below identifies the physical lens.
        if result["awbMode"] != 1:
            raise ValueError("Camera result is not in auto white balance")
        if not -5_000 <= capture["packedAtMs"] - result["resultAtMs"] <= 60_000:
            raise ValueError("Capture result and RAW16 were not delivered together")
        orientation, iso = 1, result["iso"]
        ev100 = math.log2(result["aperture"] ** 2 / (result["exposureNs"] * 1e-9))
    else:
        meta, orientation, mode, iso, ev100 = jpeg_metadata(args.camera_jpeg)
        if args.settings is None and args.mode is not None and args.mode != mode:
            parser.error(f"Camera JPEG identifies {mode}, requested {args.mode}")
        args.mode = args.mode or mode
    prepare_output(parser, args)
    if args.calibration.is_dir():
        args.calibration = args.calibration / f"{SENSOR_LENSES.get(capture.get('sensor'), 'wide')}.dng"
    lens = physical_lens(args.calibration)
    width, height = capture["width"], capture["height"]
    if (width, height) != (4096, 3072) or (result is None and (meta.get(22), meta.get(23)) != (width, height)):
        raise ValueError("Unexpected capture dimensions")
    if SENSOR_LENSES.get(capture["sensor"]) != lens or (result is None and meta.get(27) != {"wide": 1, "ultrawide": 2, "telephoto": 3}[lens]):
        raise ValueError("RAW, JPEG, and 17 Pro Max calibration disagree on the lens")
    if args.raw.stat().st_size != width * height * 2:
        raise ValueError("The captured RAW16 is incomplete")
    source = calibrated_profile(args.calibration, lens, args.mode)
    if result is not None:
        # The worker starts before the StyleTrans stage; use its metadata only if it is already here.
        style = None
        if args.style_frame and args.style_frame.exists():
            style = json.loads(args.style_frame.read_text(encoding="utf-8"))
        if style is None:
            style = {"token": result["token"], "frame": result.get("frameNumber"), "width": 4096, "height": 3072,
                     "info": {"lens": None, "zoom": None, "hdr": None, "metadataError": "rendered before StyleTrans"}}
        if style["token"] != result["token"]:
            raise ValueError("Native StyleTrans request does not match the capture token")
        style_lens = STYLE_LENSES.get(style["info"].get("lens"))
        if style_lens is not None and style_lens != lens:
            raise ValueError(f"StyleTrans lens {style_lens} differs from the RAW lens {lens}")
        if style["info"].get("zoom") is None:
            # Metadata missing: take the zoom ratio from the capture result.
            style["info"]["zoom"] = float(result.get("zoomRatio") or LENS_BASE_ZOOM[lens])
            print(f"StyleMetadata missing ({style['info'].get('metadataError')}); zoom from capture result", flush=True)
        raw_preview = np.memmap(args.raw, dtype="<u2", mode="r", shape=(height, width))
        scene_neutral, white_source = inline_scene_neutral(capture, result, style, raw_preview)
    else:
        neutral = camera2_neutral(args.scene_result, capture, args.camera_jpeg) if args.scene_result else None
        scene_neutral, white_source = select_scene_neutral(
            meta, source, args.cct_only, neutral, use_recorded_gains=args.scene_result is None,
        )
        recorded = recorded_awb_neutral(meta) if white_source == "camera2-capture-result" else None
        if recorded is not None and np.allclose(scene_neutral, recorded, rtol=0.0001):
            print("SceneWhite captureResultMatchesAisp=true", flush=True)
    scene_xyz, _ = source.white_of_neutral(scene_neutral)
    cct, duv = cct_duv(scene_xyz)
    print(f"SceneWhite source={white_source} lens={lens} cct={cct:.0f}K duv={duv:+.5f} "
          f"neutral={','.join(f'{v:.6f}' for v in scene_neutral)}", flush=True)
    raw = np.memmap(args.raw, dtype="<u2", mode="r", shape=(height, width))
    with TemporaryDirectory(prefix="anycam-raw-") as work:
        dng = Path(work) / "capture.dng"
        temporary_dng(dng, raw, capture, orientation, scene_neutral)
        frame = load_raw(dng, half_size=args.half_size)
    frame.iso, frame.ev100 = iso, ev100
    frame.neutral = scene_neutral
    if result is not None:
        # Digital zoom: the stock pipeline delivers the centre of the physical lens, scaled
        # to the StyleTrans size. Crop the RAW render the same way.
        crop = float(style["info"]["zoom"]) / LENS_BASE_ZOOM[lens]
        if crop > 1.005:
            h, w = frame.cam_rgb.shape[:2]
            ch, cw = int(round(h / crop)) // 2 * 2, int(round(w / crop)) // 2 * 2
            top, left = (h - ch) // 2, (w - cw) // 2
            frame.cam_rgb = np.ascontiguousarray(frame.cam_rgb[top:top + ch, left:left + cw])
        args.output_size = (int(style["width"]), int(style["height"]))
        print(f"Crop lens={lens} zoom={style['info']['zoom']:.2f} crop={crop:.2f} "
              f"out={args.output_size[0]}x{args.output_size[1]}", flush=True)
    if args.render_lock is not None:
        # Burst shots import torch and decode their RAW in parallel; only the colour
        # render itself runs one at a time.
        import fcntl
        lock = open(args.render_lock, "a")
        waited = perf_counter()
        fcntl.flock(lock, fcntl.LOCK_EX)
        waited = perf_counter() - waited
        if waited > .05:
            print(f"RenderQueue waited={waited:.2f}s", flush=True)
        start = perf_counter()
    render_with_retries(args, source, frame, lens, start)


def render_with_retries(args, source, frame, lens, start):
    """Double-DCP never falls back to the stock model, so a failed render is retried in
    progressively simpler forms of the same simulation before giving up."""
    import traceback

    try:
        return render_frame(args, source, frame, lens, start)
    except (Exception, SystemExit) as error:  # engines may sys.exit on missing assets
        print(f"RenderRetry stage=1 reason={error!r}", flush=True)
        traceback.print_exc()
    # Stage 2: same look at half resolution (upscaled back), spatial extras off.
    if hasattr(args, "grain") and isinstance(args.grain, bool):
        args.grain = False
    if hasattr(args, "halation"):
        args.halation = False
    if args.mode == "fuji":
        args.grain = "off"
    full = (frame.cam_rgb.shape[1], frame.cam_rgb.shape[0])
    args.output_size = getattr(args, "output_size", None) or full
    frame.cam_rgb = np.ascontiguousarray(frame.cam_rgb[::2, ::2])
    try:
        return render_frame(args, source, frame, lens, start)
    except (Exception, SystemExit) as error:  # engines may sys.exit on missing assets
        print(f"RenderRetry stage=2 reason={error!r}", flush=True)
        traceback.print_exc()
    # Stage 3: the simplest double-DCP rendering (M9 colour science, scene white).
    args.mode, args.wb, args.contrast, args.saturation, args.mono = "m9", "camera", 0, 0, False
    return render_frame(args, source, frame, lens, start)


if __name__ == "__main__":
    main()

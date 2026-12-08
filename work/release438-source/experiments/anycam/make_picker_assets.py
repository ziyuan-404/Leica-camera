"""Build the AnyCam picker/intro assets (card, example, icon, label) from the user's brand material.

Style follows the stock Leica cards: a portrait photo with a white DIN-style two-line
wordmark on the left and a round brand badge on the right; a 228x80 icon strip with the
camera product shot on the left and a feature glyph + short code on the right; and a
21 px tall label used by the intro page's previous/next navigation.

Run: build/dcp/venv/Scripts/python.exe -X utf8 make_picker_assets.py
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

Image.MAX_IMAGE_PIXELS = None
HERE = Path(__file__).resolve().parent
WORKTREE = HERE.parents[3]
MATERIAL = WORKTREE.parent / "素材"
OUT = HERE / "picker-res/res/drawable-xhdpi"
sys.path[:0] = [str(WORKTREE / "build/dcp/AnyCam")]
DIN = "C:/Windows/Fonts/bahnschrift.ttf"


def din(size, style="SemiBold"):
    font = ImageFont.truetype(DIN, size)
    font.set_variation_by_name(style)
    return font


def portrait(img, w, h, focus=0.5):
    """Cover-crop to w x h, horizontal focus 0..1."""
    img = img.convert("RGB")
    scale = max(w / img.width, h / img.height)
    img = img.resize((round(img.width * scale), round(img.height * scale)), Image.LANCZOS)
    left = int((img.width - w) * focus)
    top = (img.height - h) // 2
    return img.crop((left, top, left + w, top + h))


def badge(draw, cx, cy, r, text, accent):
    """Round black brand badge with a small wordmark and a coloured underline."""
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(18, 18, 18), outline=(70, 70, 70), width=max(1, r // 20))
    font = din(int(r * .42), "SemiBold Condensed")
    box = draw.textbbox((0, 0), text, font=font)
    tw = box[2] - box[0]
    if tw > r * 1.55:
        font = din(int(r * .42 * r * 1.55 / tw), "SemiBold Condensed")
        box = draw.textbbox((0, 0), text, font=font)
        tw = box[2] - box[0]
    th = box[3] - box[1]
    draw.text((cx - tw / 2 - box[0], cy - th / 2 - box[1] - r * .08), text, font=font, fill=(240, 240, 240))
    if accent:
        draw.rounded_rectangle((cx - r * .32, cy + r * .30, cx + r * .32, cy + r * .38), radius=r * .04, fill=accent)


def wordmark(draw, x, y, lines, size):
    """Two-line white DIN wordmark with a soft shadow, like 'LEICA / M240'."""
    font = din(size, "SemiBold")
    for i, line in enumerate(lines):
        draw.text((x, y + i * size * 1.0), line, font=font, fill=(255, 255, 255),
                  stroke_width=0)


def compose(photo, lines, badge_text, accent, w, h):
    img = photo.copy()
    shadow = Image.new("L", (w, h), 0)
    sd = ImageDraw.Draw(shadow)
    size = int(w * .074)
    x, y = int(w * .085), int(h * .44)
    font = din(size, "SemiBold")
    for i, line in enumerate(lines):
        sd.text((x, y + i * size), line, font=font, fill=150)
    shadow = shadow.filter(ImageFilter.GaussianBlur(w * .012))
    img.paste((0, 0, 0), (0, 0), shadow)
    draw = ImageDraw.Draw(img)
    wordmark(draw, x, y, lines, size)
    r = int(w * .072)
    badge(draw, int(w * .865), int(h * .478), r, badge_text, accent)
    return img


def cut_white(product):
    """Product shots on white: turn the white background transparent."""
    rgba = product.convert("RGBA")
    a = np.asarray(rgba).astype(np.int16)
    white = (a[..., :3].min(axis=-1) > 238)
    # Only the background connected to the border, via flood fill from the corners.
    mask = Image.fromarray((white * 255).astype(np.uint8))
    filled = mask.copy()
    for corner in ((0, 0), (mask.width - 1, 0), (0, mask.height - 1), (mask.width - 1, mask.height - 1)):
        if mask.getpixel(corner) == 255:
            ImageDraw.floodfill(filled, corner, 128)
    bg = np.asarray(filled) == 128
    a[..., 3] = np.where(bg, 0, a[..., 3])
    out = Image.fromarray(a.astype(np.uint8), "RGBA")
    return out.crop(out.getchannel("A").getbbox())


def feature_glyph(kind, size, color):
    """Outline glyph filling the whole size x size box (like the stock 32 px sun / PX glyphs),
    drawn 8x supersampled for crisp anti-aliased strokes."""
    ss = 8
    s = size * ss
    g = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(g)
    w = round(s * .075)          # ~2.4 px stroke at 32 px, as the stock glyphs
    m = w // 2 + ss              # keep strokes inside the box
    if kind == "film":  # film frame with sprockets
        d.rounded_rectangle((m, s * .14, s - m, s * .86), radius=s * .1, outline=color, width=w)
        for i in range(4):
            x = s * (.22 + i * .187)
            d.rounded_rectangle((x - s * .045, s * .25, x + s * .045, s * .33), radius=s * .015, fill=color)
            d.rounded_rectangle((x - s * .045, s * .67, x + s * .045, s * .75), radius=s * .015, fill=color)
    elif kind == "lmt":  # rounded square with centred ring
        d.rounded_rectangle((m, m, s - m, s - m), radius=s * .2, outline=color, width=w)
        d.ellipse((s * .29, s * .29, s * .71, s * .71), outline=color, width=w)
    elif kind == "hncs":  # colour wheel
        d.ellipse((m, m, s - m, s - m), outline=color, width=w)
        for a in range(0, 360, 60):
            d.pieslice((s * .2, s * .2, s * .8, s * .8), a, a + 30, fill=color)
    elif kind == "log":  # log curve in a rounded box
        d.rounded_rectangle((m, m, s - m, s - m), radius=s * .16, outline=color, width=w)
        pts = [(s * (.2 + .6 * t), s * (.8 - .6 * np.log1p(9 * t) / np.log(10))) for t in np.linspace(0, 1, 40)]
        d.line(pts, fill=color, width=w, joint="curve")
    elif kind == "135":  # 35 mm film canister
        d.rounded_rectangle((s * .16, s * .16, s * .7, s * .96), radius=s * .08, outline=color, width=w)
        d.rounded_rectangle((s * .3, m, s * .56, s * .16), radius=s * .03, outline=color, width=w)
        d.rounded_rectangle((s * .7, s * .34, s * .94, s * .7), radius=s * .04, outline=color, width=w)
    return g.resize((size, size), Image.LANCZOS)


def icon_strip(product, glyph, code):
    """228x80 strip laid out like the stock Leica icons (measured on m240_icon):
    camera in an 98x60 box at x 11..108 / y 10..69, a 32 px glyph, then the code
    in a light face with 23 px cap height ending by x 229."""
    strip = Image.new("RGBA", (228, 80), (0, 0, 0, 0))
    p = product.copy()
    p.thumbnail((98, 60), Image.LANCZOS)
    strip.paste(p, (11 + (98 - p.width) // 2, 10 + (60 - p.height) // 2), p)
    color = (236, 236, 236, 255)
    d = ImageDraw.Draw(strip)
    font = din(33, "Light")
    box = d.textbbox((0, 0), "H", font=font)
    cap = box[3] - box[1]
    font = din(round(33 * 23 / cap), "Light")
    box = d.textbbox((0, 0), code, font=font)
    tw = box[2] - box[0]
    tx = min(189, 227 - tw)
    gx = max(112, tx - 41)
    g = feature_glyph(glyph, 32, color)
    strip.paste(g, (gx, 24), g)
    hb = d.textbbox((0, 0), "H", font=font)
    d.text((tx - box[0], 29 - hb[1]), code, font=font, fill=color)
    return strip


def label(text):
    """Intro-page navigation label like the stock M240/M9 ones: DIN Bold SemiCondensed,
    21 px cap height (not bbox height, so rounded letters do not shrink the word)."""
    ss = 8
    font = din(26 * ss, "Bold SemiCondensed")
    tmp = Image.new("RGBA", (len(text) * 30 * ss, 50 * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(tmp)
    d.text((4 * ss, 4 * ss), text, font=font, fill=(255, 255, 255, 255))
    cap = d.textbbox((4 * ss, 4 * ss), "H", font=font)
    tmp = tmp.crop((tmp.getbbox()[0], cap[1], tmp.getbbox()[2], cap[3]))
    scale = 21 / tmp.height
    return tmp.resize((max(1, round(tmp.width * scale)), 21), Image.LANCZOS)


def srgb_profile():
    from anycam.core.dcp import DcpProfile
    from anycam.core.color import SRGB_TO_XYZ

    m = np.linalg.inv(SRGB_TO_XYZ)
    return DcpProfile(name="sRGB demo", cm=[m, m], fm=None, t1=2856.0, t2=6504.0)


def linear(img):
    a = np.asarray(img.convert("RGB")).astype(np.float32) / 255
    return np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4).astype(np.float32)


def to_image(a):
    return Image.fromarray(np.clip(np.rint(a * 255), 0, 255).astype(np.uint8))


def film_demo(img):
    from anycam.engines import film
    from anycam.engines.film_model import FilmOptions

    out, _ = film.render(linear(img), srgb_profile(), np.ones(3), 1.0, 1.0, FilmOptions(film="portra400"),
                         grain=True, halation=True, out_space="srgb", device="cpu")
    return to_image(out)


def arri_demo(img, arri_dir):
    from anycam.engines import arri

    look = arri.find_look(arri_dir, "3110")
    out, _ = arri.render(linear(img), srgb_profile(), np.ones(3), 1.0, look=look, display="sdr",
                         root=arri_dir, use_hsm=False, out_space="srgb", device="cpu")
    return to_image(out)


def save(img, name):
    img.save(OUT / name, "WEBP", quality=90, method=6)
    print("wrote", name, img.size)


def main_v1():
    m = MATERIAL
    fuji_demo = Image.open(m / "FUJIFILM X100VI DEMO.png").convert("RGB")
    x2d_demo = Image.open(m / "HASSELBLAD X2D II 100C HNCS DEMO.jpg")
    x2d_demo.draft("RGB", (3000, 2250))
    x2d_demo = x2d_demo.convert("RGB")
    oppo_demo = Image.open(m / "OPPOFindX9Ultra DEMO.jpg.webp").convert("RGB")
    fuji_cam = cut_white(Image.open(m / "FUJIFILM X100VI ICON.jpg"))
    x2d_cam = cut_white(Image.open(m / "HASSELBLAD X2D II 100C HNCS ICON.png"))
    oppo_cam = Image.open(m / "OPPOFindX9Ultra ICON.png").convert("RGBA")
    oppo_cam = oppo_cam.crop(oppo_cam.getbbox())
    arri_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else WORKTREE.parent / "_anycam_debug/arri"

    film_base = film_demo(portrait(fuji_demo, 900, 1200, .35))
    arri_base = arri_demo(portrait(oppo_demo, 900, 1200, .55), arri_dir)
    specs = {
        "fuji": (portrait(fuji_demo, 900, 1200, .35), ("FUJIFILM", "X100VI"), "FUJIFILM", (200, 30, 40), fuji_cam, "film", "FS", "X100VI"),
        "x2d": (portrait(x2d_demo, 900, 1200, .45), ("HASSELBLAD", "X2D II"), "H", (230, 120, 40), x2d_cam, "hncs", "HNCS", "X2D"),
        "oppo": (portrait(oppo_demo, 900, 1200, .55), ("OPPO", "X9 ULTRA"), "OPPO", (235, 110, 40), oppo_cam, "lmt", "LMT", "X9U"),
        "film": (film_base, ("FOTUFILM", "PORTRA 400"), "FOTU", (240, 190, 40), None, "135", "135", "FILM"),
        "arri": (arri_base, ("ARRI", "LOGC3"), "ARRI", (60, 140, 220), None, "log", "LOG", "LogC3"),
    }
    for key, (photo, lines, badge_text, accent, product, glyph, code, nav) in specs.items():
        card = compose(photo, lines, badge_text, accent, 900, 1200)
        save(card, f"{key}_card.webp")
        save(card.resize((600, 800), Image.LANCZOS), f"{key}_example.webp")
        if product is None:
            # No product shot supplied: keep the existing drawn camera if present.
            existing = OUT / f"{key}_icon.webp"
            product = Image.open(existing).convert("RGBA").crop((0, 0, 104, 80)) if existing.exists() else feature_glyph(glyph, 60, (230, 230, 230, 255))
            product = product.crop(product.getbbox())
        save(icon_strip(product, glyph, code), f"{key}_icon.webp")
        save(label(nav), f"{key}_label_icon.webp")





# ---- v2: brand material from 素材 (text logos, round badges, product shots, demos) ----

def svg_path_mask(svg_path, height):
    """Rasterise the single-colour path(s) of a simple SVG (M/L/H/V/Q/Z, absolute) to an L mask."""
    import re
    text = Path(svg_path).read_text(encoding="utf-8")
    vb = [float(v) for v in re.search(r'viewBox="([^"]+)"', text).group(1).split()]
    scale = height / vb[3]
    width = int(round(vb[2] * scale))
    mask = np.zeros((height, width), bool)
    for d in re.findall(r' d="([^"]+)"', text):
        tokens = re.findall(r"[MLHVQZmlhvqz]|-?\d*\.?\d+(?:e-?\d+)?", d)
        i, cur, start, sub = 0, (0.0, 0.0), (0.0, 0.0), []
        polys = []
        cmd = None
        def num():
            nonlocal i
            v = float(tokens[i]); i += 1; return v
        while i < len(tokens):
            if tokens[i].isalpha():
                cmd = tokens[i]; i += 1
            if cmd == "M":
                if sub: polys.append(sub)
                cur = (num(), num()); start = cur; sub = [cur]; cmd = "L"
            elif cmd == "L":
                cur = (num(), num()); sub.append(cur)
            elif cmd == "H":
                cur = (num(), cur[1]); sub.append(cur)
            elif cmd == "V":
                cur = (cur[0], num()); sub.append(cur)
            elif cmd == "Q":
                c = (num(), num()); e = (num(), num())
                for t in np.linspace(0, 1, 9)[1:]:
                    sub.append(((1-t)**2*cur[0]+2*(1-t)*t*c[0]+t*t*e[0], (1-t)**2*cur[1]+2*(1-t)*t*c[1]+t*t*e[1]))
                cur = e
            elif cmd in "Zz":
                if sub: polys.append(sub)
                sub = []; cur = start
            else:
                raise ValueError(f"unsupported SVG command {cmd}")
        if sub: polys.append(sub)
        for poly in polys:  # even-odd fill
            m = Image.new("L", (width, height), 0)
            ImageDraw.Draw(m).polygon([((x - vb[0]) * scale, (y - vb[1]) * scale) for x, y in poly], fill=255)
            mask ^= np.asarray(m) > 127
    return Image.fromarray((mask * 255).astype(np.uint8))


def logo_white(img, keep_red=False):
    """Dark/neutral logo pixels become white; saturated red (Fuji's i) is kept."""
    rgba = img.convert("RGBA")
    a = np.asarray(rgba).astype(np.float32)
    rgb, alpha = a[..., :3], a[..., 3]
    if img.mode in ("RGB", "CMYK", "P") and not ("transparency" in img.info):
        # Opaque logo on white: alpha from darkness.
        alpha = np.clip((255 - rgb.min(axis=-1)) * 1.4, 0, 255)
    red = (rgb[..., 0] > 140) & (rgb[..., 0] - rgb[..., 1:].max(axis=-1) > 60)
    out = np.empty_like(a)
    out[..., :3] = 255
    if keep_red:
        out[..., :3][red] = rgb[red]
    out[..., 3] = alpha
    im = Image.fromarray(out.astype(np.uint8), "RGBA")
    return im.crop(im.getchannel("A").getbbox())


def red_on_black(img):
    """Fuji badge: keep the red mark, turn the white parts black."""
    rgba = img.convert("RGBA")
    a = np.asarray(rgba).astype(np.float32)
    rgb = a[..., :3]
    red = (rgb[..., 0] > 120) & (rgb[..., 0] - rgb[..., 1:].max(axis=-1) > 50)
    out = np.zeros_like(a)
    out[..., :3][red] = rgb[red]
    out[..., 3] = np.where(red, 255, np.where(a[..., 3] > 0, 255, 0))
    out[..., :3][~red] = (14, 14, 14)
    return Image.fromarray(out.astype(np.uint8), "RGBA")


def white_on_black(img):
    """Black mark on white -> white mark on transparent."""
    g = np.asarray(img.convert("L")).astype(np.float32)
    alpha = np.clip((255 - g) * 1.3, 0, 255)
    out = np.zeros(g.shape + (4,), np.uint8)
    out[..., :3] = 255
    out[..., 3] = alpha.astype(np.uint8)
    im = Image.fromarray(out, "RGBA")
    return im.crop(im.getchannel("A").getbbox())


def light_on_dark(img):
    """Light mark on black -> light mark on transparent."""
    g = np.asarray(img.convert("L")).astype(np.float32)
    out = np.zeros(g.shape + (4,), np.uint8)
    out[..., :3] = 255
    out[..., 3] = np.clip((g - 40) * 1.4, 0, 255).astype(np.uint8)
    im = Image.fromarray(out, "RGBA")
    return im.crop(im.getchannel("A").getbbox())


def blue_on_clear(img):
    """ARRI roundel: keep the blue, drop the white."""
    a = np.asarray(img.convert("RGBA")).astype(np.float32)
    rgb = a[..., :3]
    alpha = np.clip((255 - rgb.min(axis=-1)) * 1.3, 0, 255)
    a[..., 3] = alpha
    im = Image.fromarray(a.astype(np.uint8), "RGBA")
    return im.crop(im.getchannel("A").getbbox())


def disc_badge(mark, r, fill=(18, 18, 18), cover=False, frac=.62):
    size = 2 * r
    ss = 4
    big = Image.new("RGBA", (size * ss, size * ss), (0, 0, 0, 0))
    disc = Image.new("L", big.size, 0)
    ImageDraw.Draw(disc).ellipse((0, 0, size * ss - 1, size * ss - 1), fill=255)
    if cover:
        m = mark.convert("RGBA").resize(big.size, Image.LANCZOS)
        big.paste(m, (0, 0), m)
        big.putalpha(disc)
    else:
        big.paste(fill + (255,), (0, 0), disc)
        m = mark.copy()
        m.thumbnail((int(size * ss * frac), int(size * ss * frac)), Image.LANCZOS)
        big.paste(m, ((big.width - m.width) // 2, (big.height - m.height) // 2), m)
        ring = Image.new("L", big.size, 0)
        ImageDraw.Draw(ring).ellipse((0, 0, size * ss - 1, size * ss - 1), outline=255, width=ss * max(1, r // 22))
        big.paste((70, 70, 70, 255), (0, 0), ring)
    return big.resize((size, size), Image.LANCZOS)


def compose_v2(photo, logo, model, badge_img, w, h):
    img = photo.convert("RGB").copy()
    size = int(w * .074)
    x, y = int(w * .085), int(h * .44)
    lg = logo.copy()
    lh = int(size * .78)
    lg = lg.resize((max(1, round(lg.width * lh / lg.height)), lh), Image.LANCZOS)
    if lg.width > w * .55:
        lg = lg.resize((int(w * .55), max(1, round(lg.height * w * .55 / lg.width))), Image.LANCZOS)
    font = din(size, "SemiBold")
    # Soft shadow under both lines, like the stock cards.
    shadow = Image.new("L", (w, h), 0)
    shadow.paste(lg.getchannel("A"), (x, y + (size - lg.height) // 2))
    ImageDraw.Draw(shadow).text((x, y + size), model, font=font, fill=255)
    shadow = shadow.point(lambda v: v * 150 // 255).filter(ImageFilter.GaussianBlur(w * .012))
    img.paste((0, 0, 0), (0, 0), shadow)
    img.paste(lg, (x, y + (size - lg.height) // 2), lg)
    ImageDraw.Draw(img).text((x, y + size), model, font=font, fill=(255, 255, 255))
    r = int(w * .072)
    b = badge_img(r)
    img.paste(b, (int(w * .865) - r, int(h * .478) - r), b)
    return img


def main():
    m = MATERIAL
    def find(prefix):
        hits = sorted(p for p in m.iterdir() if p.name.lower().startswith(prefix.lower()))
        if not hits:
            raise FileNotFoundError(prefix)
        return hits[0]

    x2d_demo = Image.open(find("HASSELBLAD X2D II 100C HNCS DEMO"))
    x2d_demo.draft("RGB", (3000, 2250))
    demos = {
        "fuji": portrait(Image.open(find("FUJIFILM X100VI DEMO")), 900, 1200, .35),
        "x2d": portrait(x2d_demo.convert("RGB"), 900, 1200, .45),
        "oppo": portrait(Image.open(find("OPPOFindX9Ultra DEMO")), 900, 1200, .55),
        # The ARRI frame carries a 'Rec 709 / ALEXA 35' caption at the bottom right: crop left.
        "arri": portrait(Image.open(find("ARRI C3 DEMO")).crop((0, 0, 700, 560)), 900, 1200, .25),
        "film": portrait(Image.open(find("FotuFilm 光谱胶片demo")), 900, 1200, .5),
    }
    logos = {
        "fuji": logo_white(Image.open(find("FUJIFILM TEXTLOGO")), keep_red=True),
        "x2d": logo_white(Image.open(find("Hasselblad TEXTLOGO")).crop((0, 0, 1000, 240))),
        "oppo": logo_white(Image.open(find("OPPO TEXELOGO"))),
        "arri": logo_white(Image.open(find("Arri_TEXTlogo"))),
        "film": None,
    }
    film_mask = svg_path_mask(find("FotuFilm 光谱胶片 textlogo.svg"), 200)
    film_logo = Image.new("RGBA", film_mask.size, (255, 255, 255, 0))
    film_logo.putalpha(film_mask)
    logos["film"] = film_logo.crop(film_mask.getbbox())
    marks = {
        "fuji": lambda r: disc_badge(red_on_black(Image.open(find("Fujifilm_Logo"))), r, frac=.66),
        "x2d": lambda r: disc_badge(white_on_black(Image.open(find("Hasselblad_Logo")).convert("RGB").crop((0, 0, 1920, 1000))), r, frac=.6),
        "oppo": lambda r: disc_badge(light_on_dark(Image.open(find("oppo_Logo"))), r, frac=.9),
        "arri": lambda r: disc_badge(blue_on_clear(Image.open(find("ARRI LOGO"))), r, fill=(236, 236, 236), frac=.74),
        "film": lambda r: disc_badge(Image.open(find("FotuFilm 光谱胶片icon.png")), r, cover=True),
    }
    products = {
        "fuji": cut_white(Image.open(find("FUJIFILM X100VI ICON"))),
        "x2d": cut_white(Image.open(find("HASSELBLAD X2D II 100C HNCS ICON"))),
        "oppo": Image.open(find("OPPOFindX9Ultra ICON")).convert("RGBA"),
        "arri": cut_white(Image.open(find("ARRI ICON"))),
        "film": cut_white(Image.open(find("FotuFilm 光谱胶片icon.webp"))),
    }
    products["oppo"] = products["oppo"].crop(products["oppo"].getchannel("A").getbbox())
    models = {"fuji": "X100VI", "x2d": "X2D II", "oppo": "X9 ULTRA", "arri": "LOGC3", "film": "PORTRA 400"}
    glyphs = {"fuji": ("film", "FS"), "x2d": ("hncs", "HNCS"), "oppo": ("lmt", "LMT"), "arri": ("log", "LOG"), "film": ("135", "135")}
    navs = {"fuji": "X100VI", "x2d": "X2D", "oppo": "X9U", "arri": "LOGC3", "film": "FILM"}
    for key in demos:
        card = compose_v2(demos[key], logos[key], models[key], marks[key], 900, 1200)
        save(card, f"{key}_card.webp")
        save(card.resize((600, 800), Image.LANCZOS), f"{key}_example.webp")
        glyph, code = glyphs[key]
        save(icon_strip(products[key], glyph, code), f"{key}_icon.webp")
        save(label(navs[key]), f"{key}_label_icon.webp")





# ---- v3: positions measured on the stock m10r_card (900x1200): wordmark at x=91,
# line 1 caps 538..592, line 2 caps from 607; the Leica red dot centred at (797, 600), 94 px.

def compose_v3(photo, logo, model, mark, w, h):
    k = w / 900
    img = photo.convert("RGB").copy()
    cap = round(55 * k)
    x, y1, y2 = round(91 * k), round(538 * k), round(607 * k)
    lg = logo.resize((max(1, round(logo.width * cap / logo.height)), cap), Image.LANCZOS)
    if lg.width > 330 * k:
        lg = lg.resize((round(330 * k), max(1, round(lg.height * 330 * k / lg.width))), Image.LANCZOS)
    probe = din(100, "SemiBold")
    hb = ImageDraw.Draw(img).textbbox((0, 0), "H", font=probe)
    font = din(round(100 * cap / (hb[3] - hb[1])), "SemiBold")
    hb = ImageDraw.Draw(img).textbbox((0, 0), "H", font=font)
    ly = y1 + (cap - lg.height) // 2
    shadow = Image.new("L", (w, h), 0)
    shadow.paste(lg.getchannel("A"), (x, ly))
    ImageDraw.Draw(shadow).text((x - hb[0], y2 - hb[1]), model, font=font, fill=255)
    shadow = shadow.point(lambda v: v * 150 // 255).filter(ImageFilter.GaussianBlur(w * .012))
    img.paste((0, 0, 0), (0, 0), shadow)
    img.paste(lg, (x, ly), lg)
    ImageDraw.Draw(img).text((x - hb[0], y2 - hb[1]), model, font=font, fill=(255, 255, 255))
    # Brand mark in its own shape, centred where the Leica dot sits, 94 px tall (wider marks up to 124 px).
    m = mark.copy()
    m.thumbnail((round(124 * k), round(94 * k)), Image.LANCZOS)
    cx, cy = round(797 * k), round(600 * k)
    img.paste(m, (cx - m.width // 2, cy - m.height // 2), m)
    return img


def main():
    m = MATERIAL
    def find(prefix):
        return sorted(p for p in m.iterdir() if p.name.lower().startswith(prefix.lower()))[0]

    x2d_demo = Image.open(find("HASSELBLAD X2D II 100C HNCS DEMO"))
    x2d_demo.draft("RGB", (3000, 2250))
    demos = {
        "fuji": portrait(Image.open(find("FUJIFILM X100VI DEMO")), 900, 1200, .35),
        "x2d": portrait(x2d_demo.convert("RGB"), 900, 1200, .45),
        "oppo": portrait(Image.open(find("OPPOFindX9Ultra DEMO")), 900, 1200, .55),
        "arri": portrait(Image.open(find("ARRI C3 DEMO")).crop((0, 0, 700, 560)), 900, 1200, .25),
        "film": portrait(Image.open(find("FotuFilm 光谱胶片demo")), 900, 1200, .5),
    }
    film_mask = svg_path_mask(find("FotuFilm 光谱胶片 textlogo.svg"), 200)
    film_logo = Image.new("RGBA", film_mask.size, (255, 255, 255, 0))
    film_logo.putalpha(film_mask)
    logos = {
        "fuji": logo_white(Image.open(find("FUJIFILM TEXTLOGO")), keep_red=True),
        "x2d": logo_white(Image.open(find("Hasselblad TEXTLOGO")).crop((0, 0, 1000, 240))),
        "oppo": logo_white(Image.open(find("OPPO TEXELOGO"))),
        "arri": logo_white(Image.open(find("Arri_TEXTlogo"))),
        "film": film_logo.crop(film_mask.getbbox()),
    }
    fuji_mark = red_on_black(Image.open(find("Fujifilm_Logo")))
    fuji_mark = fuji_mark.crop(fuji_mark.getchannel("A").getbbox())
    film_icon = Image.open(find("FotuFilm 光谱胶片icon.png")).convert("RGBA")
    marks = {
        "fuji": fuji_mark,
        "x2d": white_on_black(Image.open(find("Hasselblad_Logo")).convert("RGB").crop((0, 0, 1920, 1000))),
        "oppo": light_on_dark(Image.open(find("oppo_Logo"))),
        "arri": blue_on_clear(Image.open(find("ARRI LOGO"))),
        "film": film_icon.crop(film_icon.getchannel("A").getbbox()),
    }
    products = {
        "fuji": cut_white(Image.open(find("FUJIFILM X100VI ICON"))),
        "x2d": cut_white(Image.open(find("HASSELBLAD X2D II 100C HNCS ICON"))),
        "oppo": Image.open(find("OPPOFindX9Ultra ICON")).convert("RGBA"),
        "arri": cut_white(Image.open(find("ARRI ICON"))),
        "film": cut_white(Image.open(find("FotuFilm 光谱胶片icon.webp"))),
    }
    products["oppo"] = products["oppo"].crop(products["oppo"].getchannel("A").getbbox())
    models = {"fuji": "X100VI", "x2d": "X2D II", "oppo": "X9 ULTRA", "arri": "LOGC3", "film": "PORTRA 400"}
    glyphs = {"fuji": ("film", "FS"), "x2d": ("hncs", "HNCS"), "oppo": ("lmt", "LMT"), "arri": ("log", "LOG"), "film": ("135", "135")}
    navs = {"fuji": "X100VI", "x2d": "X2D", "oppo": "X9U", "arri": "LOGC3", "film": "FILM"}
    for key in demos:
        save(compose_v3(demos[key], logos[key], models[key], marks[key], 900, 1200), f"{key}_card.webp")
        save(compose_v3(demos[key].resize((600, 800), Image.LANCZOS), logos[key], models[key], marks[key], 600, 800),
             f"{key}_example.webp")
        glyph, code = glyphs[key]
        save(icon_strip(products[key], glyph, code), f"{key}_icon.webp")
        save(label(navs[key]), f"{key}_label_icon.webp")


if __name__ == "__main__" and "--badges" not in sys.argv:
    main()


# ---- camera badge marks: round brand discs for the shooting screen's simulation button,
# where the stock button shows the Leica red dot.
def badge_marks():
    m = MATERIAL

    def find(prefix):
        return sorted(p for p in m.iterdir() if p.name.lower().startswith(prefix.lower()))[0]

    fuji = red_on_black(Image.open(find("Fujifilm_Logo")))
    fuji = fuji.crop(fuji.getchannel("A").getbbox())
    film = Image.open(find("FotuFilm 光谱胶片icon.png")).convert("RGBA")
    discs = {
        "fuji": disc_badge(fuji, 48, frac=.64),
        "x2d": disc_badge(white_on_black(Image.open(find("Hasselblad_Logo")).convert("RGB").crop((0, 0, 1920, 1000))), 48, frac=.62),
        "oppo": disc_badge(light_on_dark(Image.open(find("oppo_Logo"))), 48, frac=.92),
        "arri": disc_badge(blue_on_clear(Image.open(find("ARRI LOGO"))), 48, fill=(236, 236, 236), frac=.78),
        "film": disc_badge(film.crop(film.getchannel("A").getbbox()), 48, cover=True),
    }
    for key, disc in discs.items():
        save(disc, f"{key}_badge.webp")


if __name__ == "__main__" and "--badges" in sys.argv:
    badge_marks()

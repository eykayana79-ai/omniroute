"""Roselle carousel video renderer (premium + sales versions).

Usage: python3 render.py premium|sales
Full-body photos go in assets/card1.jpg ... card4.jpg (jpg/png). Missing ones get a placeholder.
"""
import math
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).parent
ASSETS = ROOT / "assets"
FONTS = ROOT / "fonts"
OUT = ROOT / "out"

W, H, FPS, DUR = 1080, 1920, 30, 7.0
CARD_W, CARD_H, CARD_TOP, STEP, BORDER = 580, 725, 440, 640, 7
N_CARDS = 3
CTA_Y = 1285
ROSE = (214, 92, 128)
ROSE_DARK = (176, 58, 96)
CREAM = (255, 246, 240)

CARD_LABELS = ["FOTO 1", "FOTO 2", "FOTO 3"]
# (start, end) of each slide move, in seconds. Last card holds longest.
MOVES = [(1.3, 1.9), (3.1, 3.7)]

CONFIG = {
    "premium": {
        "cta": "ORDER NOW  •  FEW PIECES AVAILABLE",
        "overlay": 0.16,
    },
    "sales": {
        "cta": "STOK TERHAD • CHECKOUT SEKARANG!",
        "overlay": 0.14,
        "badge": "LIVE 8PM",
        "price": "RM XX",
        "price_note": "harga LIVE",
        "sub": "Mekar Raya  •  3 Pilihan Warna",
    },
}


def font(name, size, variation=None):
    f = ImageFont.truetype(str(FONTS / name), size)
    if variation:
        f.set_variation_by_name(variation)
    return f


def ease(t):
    return 4 * t**3 if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2


def ease_out_back(t):
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2


def clamp01(x):
    return max(0.0, min(1.0, x))


def cover(img, w, h):
    s = max(w / img.width, h / img.height)
    img = img.resize((round(img.width * s), round(img.height * s)), Image.LANCZOS)
    x, y = (img.width - w) // 2, (img.height - h) // 2
    return img.crop((x, y, x + w, y + h))


def load_bg():
    src = Image.open(ASSETS / "bg_detail.jpg").convert("RGB")
    # Render bg slightly larger so it can do a slow push-in.
    return cover(src, int(W * 1.08), int(H * 1.08))


def placeholder(i):
    img = Image.new("RGB", (CARD_W, CARD_H), (247, 214, 222))
    d = ImageDraw.Draw(img)
    for y in range(CARD_H):
        k = y / CARD_H
        d.line([(0, y), (CARD_W, y)], fill=(int(250 - 20 * k), int(222 - 40 * k), int(228 - 30 * k)))
    # simple silhouette
    cx = CARD_W // 2
    d.ellipse([cx - 70, 150, cx + 70, 300], fill=(232, 170, 186))
    d.polygon([(cx - 90, 300), (cx + 90, 300), (cx + 210, 880), (cx - 210, 880)], fill=(232, 170, 186))
    f = font("Poppins-SemiBold.ttf", 40)
    d.multiline_text((cx, 520), CARD_LABELS[i], font=f, fill=(150, 60, 90), anchor="mm", align="center", spacing=14)
    return img


def load_cards():
    cards = []
    for i in range(N_CARDS):
        found = None
        for ext in ("jpg", "jpeg", "png", "webp"):
            p = ASSETS / f"card{i + 1}.{ext}"
            if p.exists():
                found = p
                break
        img = cover(Image.open(found).convert("RGB"), CARD_W, CARD_H) if found else placeholder(i)
        framed = Image.new("RGB", (CARD_W + 2 * BORDER, CARD_H + 2 * BORDER), (255, 255, 255))
        framed.paste(img, (BORDER, BORDER))
        cards.append(framed)
    return cards


def make_shadow():
    w, h = CARD_W + 2 * BORDER, CARD_H + 2 * BORDER
    pad = 60
    sh = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rectangle([pad, pad + 14, pad + w, pad + h + 14], fill=(40, 10, 20, 110))
    return sh.filter(ImageFilter.GaussianBlur(24)), pad


def carousel_pos(t):
    p = 0.0
    for s, e in MOVES:
        p += ease(clamp01((t - s) / (e - s)))
    return p


def pill(draw_img, text, cy, alpha, filled, scale=1.0):
    f = font("Poppins-SemiBold.ttf", int(31 * scale))
    tmp = ImageDraw.Draw(draw_img)
    tw = tmp.textlength(text, font=f)
    pw, ph = tw + 84 * scale, 80 * scale
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    box = [W / 2 - pw / 2, cy - ph / 2, W / 2 + pw / 2, cy + ph / 2]
    a = int(255 * alpha)
    if filled:
        d.rounded_rectangle([box[0], box[1] + 8, box[2], box[3] + 8], radius=ph / 2, fill=(*ROSE_DARK, a))
        d.rounded_rectangle(box, radius=ph / 2, fill=(*ROSE, a), outline=(255, 255, 255, a), width=4)
    else:
        d.rounded_rectangle(box, radius=ph / 2, fill=(0, 0, 0, int(70 * alpha)), outline=(255, 255, 255, int(220 * alpha)), width=3)
    d.text((W / 2, cy), text, font=f, fill=(255, 255, 255, a), anchor="mm")
    return layer


def render(version):
    cfg = CONFIG[version]
    bg = load_bg()
    cards = load_cards()
    shadow, spad = make_shadow()
    OUT.mkdir(exist_ok=True)
    out_path = OUT / f"roselle_carousel_{version}.mp4"
    cmd = [
        "ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
        "-r", str(FPS), "-i", "-", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
        "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-preset", "medium",
        "-c:a", "aac", "-movflags", "+faststart", str(out_path),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n = int(DUR * FPS)
    for fi in range(n):
        t = fi / FPS
        # Background: slow push-in + dim overlay
        z = 1.0 + 0.035 * (t / DUR)
        bw, bh = int(W * z), int(H * z)
        bgs = bg.resize((bw, bh), Image.BILINEAR)
        frame = bgs.crop(((bw - W) // 2, (bh - H) // 2, (bw - W) // 2 + W, (bh - H) // 2 + H)).convert("RGBA")
        frame = Image.alpha_composite(frame, Image.new("RGBA", (W, H), (30, 8, 16, int(255 * cfg["overlay"]))))

        # Carousel
        p = carousel_pos(t)
        intro = ease(clamp01(t / 0.6))
        for i, card in enumerate(cards):
            cx = W / 2 + (i - p) * STEP + (1 - intro) * 300
            x = int(cx - card.width / 2)
            if x > W or x + card.width < 0:
                continue
            frame.alpha_composite(shadow, (x - spad, CARD_TOP - BORDER - spad))
            frame.paste(card, (x, CARD_TOP - BORDER))

        cta_alpha = ease(clamp01((t - 0.5) / 0.5))
        cta_y = CTA_Y
        if version == "premium":
            frame = Image.alpha_composite(frame, pill(frame, cfg["cta"], cta_y + 20 * (1 - cta_alpha), cta_alpha, False))
        else:
            pulse = 1 + 0.04 * math.sin(t * 2 * math.pi * 1.4) if t > 1.0 else 1.0
            frame = Image.alpha_composite(frame, pill(frame, cfg["cta"], cta_y + 20 * (1 - cta_alpha), cta_alpha, True, pulse))
            frame = sales_extras(frame, cfg, t)
        proc.stdin.write(frame.convert("RGB").tobytes())
    proc.stdin.close()
    proc.wait()
    return out_path


def sales_extras(frame, cfg, t):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    # Sub-title under baked "Pick Your Favourite"
    sa = ease(clamp01((t - 0.3) / 0.5))
    if sa > 0:
        f = font("Poppins-Medium.ttf", 28)
        d.text((W / 2, 378), cfg["sub"].upper(), font=f, fill=(255, 255, 255, int(235 * sa)), anchor="mm")

    # LIVE badge top-left, blinking dot
    ba = ease(clamp01((t - 0.2) / 0.4))
    if ba > 0:
        f = font("Poppins-ExtraBold.ttf", 34)
        bx, by = 60, 120
        tw = d.textlength(cfg["badge"], font=f)
        d.rounded_rectangle([bx, by, bx + tw + 96, by + 66], radius=33, fill=(230, 40, 70, int(255 * ba)))
        dot = 255 if int(t * 2) % 2 == 0 else 90
        d.ellipse([bx + 24, by + 22, bx + 46, by + 44], fill=(255, 255, 255, int(dot * ba)))
        d.text((bx + 62, by + 33), cfg["badge"], font=f, fill=(255, 255, 255, int(255 * ba)), anchor="lm")

    frame = Image.alpha_composite(frame, layer)

    # Price sticker pops on the hero card (after last move)
    pt = clamp01((t - 3.9) / 0.45)
    if pt > 0:
        s = max(0.01, ease_out_back(pt))
        size = 200
        st = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        sd = ImageDraw.Draw(st)
        sd.ellipse([0, 0, size - 1, size - 1], fill=(*CREAM, 255), outline=(*ROSE, 255), width=8)
        sd.text((size / 2, size / 2 - 22), cfg["price"], font=font("Poppins-ExtraBold.ttf", 48), fill=(*ROSE_DARK, 255), anchor="mm")
        sd.text((size / 2, size / 2 + 38), cfg["price_note"], font=font("Poppins-Medium.ttf", 23), fill=(120, 60, 80, 255), anchor="mm")
        sz = int(size * s)
        st = st.resize((sz, sz), Image.LANCZOS).rotate(-10, resample=Image.BICUBIC, expand=True)
        cx, cy = W / 2 + CARD_W / 2 - 20, CARD_TOP + 40
        frame.alpha_composite(st, (int(cx - st.width / 2), int(cy - st.height / 2)))
    return frame


if __name__ == "__main__":
    versions = sys.argv[1:] or ["premium", "sales"]
    for v in versions:
        print(render(v))

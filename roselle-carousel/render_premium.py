"""Roselle Mekar Raya — premium carousel, two sizes.

Usage: python3 render_premium.py [feed] [tiktok]
  feed   = 1080x1350 (4:5, same ratio as the original photos)
  tiktok = 1080x1920 (9:16)
Photos: assets/bg_detail.jpg (background), assets/card1..3.jpg (carousel).
"""
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).parent
ASSETS = ROOT / "assets"
FONTS = ROOT / "fonts"
OUT = ROOT / "out"

FPS, DUR = 30, 7.0
MOVES = [(1.3, 1.9), (3.1, 3.7)]  # slide 1→2, 2→3; card 3 holds until loop
TITLE = "Mekar Raya Collection"
SUBTITLE = "AVAILABLE NOW"

# Cards are centred on the canvas. The text block sits in the free band
# between the cards and the Roselle logo baked into the background photo.
SIZES = {
    "feed": {"W": 1080, "H": 1350, "card_w": 500, "step": 556, "title_size": 50, "sub_size": 22, "text_gap": 46},
    "tiktok": {"W": 1080, "H": 1920, "card_w": 620, "step": 690, "title_size": 62, "sub_size": 26, "text_gap": 70},
}
BORDER = 7
CARD_RATIO = 1.25  # 4:5 portrait, same as source photos, so nothing is cropped


def font(name, size, variation=None):
    f = ImageFont.truetype(str(FONTS / name), size)
    if variation:
        f.set_variation_by_name(variation)
    return f


def ease(t):
    return 4 * t**3 if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2


def clamp01(x):
    return max(0.0, min(1.0, x))


def cover(img, w, h):
    s = max(w / img.width, h / img.height)
    img = img.resize((round(img.width * s), round(img.height * s)), Image.LANCZOS)
    x, y = (img.width - w) // 2, (img.height - h) // 2
    return img.crop((x, y, x + w, y + h))


def spaced_width(draw, text, f, tracking):
    return sum(draw.textlength(c, font=f) for c in text) + tracking * (len(text) - 1)


def draw_spaced(draw, cx, cy, text, f, tracking, fill):
    x = cx - spaced_width(draw, text, f, tracking) / 2
    for c in text:
        draw.text((x, cy), c, font=f, fill=fill, anchor="lm")
        x += draw.textlength(c, font=f) + tracking


def build_text_block(W, cfg):
    """Pre-render the title block once (RGBA, with soft shadow). Returns image + its height."""
    title_f = font("PlayfairDisplay-Italic.ttf", cfg["title_size"], "Medium Italic")
    sub_f = font("Poppins-Medium.ttf", cfg["sub_size"])
    tracking = cfg["sub_size"] * 0.42
    bh = int(cfg["title_size"] * 1.4 + cfg["sub_size"] * 3.4)
    layer = Image.new("RGBA", (W, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    ty = int(cfg["title_size"] * 0.6)
    d.text((W / 2, ty), TITLE, font=title_f, fill=(255, 255, 255, 255), anchor="mm")

    # Thin ornament lines either side of the subtitle + the subtitle itself
    sy = int(ty + cfg["title_size"] * 0.62 + cfg["sub_size"] * 1.5)
    sw = spaced_width(d, SUBTITLE, sub_f, tracking)
    line_len, pad = cfg["sub_size"] * 2.6, cfg["sub_size"] * 0.9
    d.line([(W / 2 - sw / 2 - pad - line_len, sy), (W / 2 - sw / 2 - pad, sy)], fill=(255, 255, 255, 230), width=2)
    d.line([(W / 2 + sw / 2 + pad, sy), (W / 2 + sw / 2 + pad + line_len, sy)], fill=(255, 255, 255, 230), width=2)
    draw_spaced(d, W / 2, sy, SUBTITLE, sub_f, tracking, (255, 255, 255, 255))

    # Soft dark glow so the white text reads on the busy floral background
    alpha = layer.split()[3]
    glow = Image.new("RGBA", layer.size, (60, 15, 30, 0))
    glow.putalpha(alpha.filter(ImageFilter.GaussianBlur(10)).point(lambda a: int(a * 0.75)))
    out = Image.alpha_composite(glow, layer)
    return out


def load_cards(card_w):
    card_h = int(card_w * CARD_RATIO)
    cards = []
    for i in range(3):
        img = cover(Image.open(ASSETS / f"card{i + 1}.jpg").convert("RGB"), card_w, card_h)
        framed = Image.new("RGB", (card_w + 2 * BORDER, card_h + 2 * BORDER), (255, 255, 255))
        framed.paste(img, (BORDER, BORDER))
        cards.append(framed)
    return cards


def make_shadow(w, h):
    pad = 60
    sh = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rectangle([pad, pad + 14, pad + w, pad + h + 14], fill=(40, 10, 20, 110))
    return sh.filter(ImageFilter.GaussianBlur(24)), pad


def carousel_pos(t):
    return sum(ease(clamp01((t - s) / (e - s))) for s, e in MOVES)


def render(size):
    cfg = SIZES[size]
    W, H = cfg["W"], cfg["H"]
    bg = cover(Image.open(ASSETS / "bg_detail.jpg").convert("RGB"), int(W * 1.08), int(H * 1.08))
    cards = load_cards(cfg["card_w"])
    cw, ch = cards[0].size
    card_top = (H - ch) // 2  # dead centre
    shadow, spad = make_shadow(cw, ch)
    text = build_text_block(W, cfg)
    text_top = card_top + ch + cfg["text_gap"]

    OUT.mkdir(exist_ok=True)
    out_path = OUT / f"roselle_mekar_raya_{size}_{W}x{H}.mp4"
    cmd = [
        "ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
        "-r", str(FPS), "-i", "-", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
        "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-preset", "medium",
        "-c:a", "aac", "-movflags", "+faststart", str(out_path),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for fi in range(int(DUR * FPS)):
        t = fi / FPS
        z = 1.0 + 0.035 * (t / DUR)
        bw, bh = int(W * 1.08 * z), int(H * 1.08 * z)
        bgs = bg.resize((bw, bh), Image.BILINEAR)
        frame = bgs.crop(((bw - W) // 2, (bh - H) // 2, (bw - W) // 2 + W, (bh - H) // 2 + H)).convert("RGBA")
        frame = Image.alpha_composite(frame, Image.new("RGBA", (W, H), (30, 8, 16, 40)))

        p = carousel_pos(t)
        intro = ease(clamp01(t / 0.6))
        for i, card in enumerate(cards):
            cx = W / 2 + (i - p) * cfg["step"] + (1 - intro) * 300
            x = int(cx - cw / 2)
            if x > W or x + cw < 0:
                continue
            frame.alpha_composite(shadow, (x - spad, card_top - spad))
            frame.paste(card, (x, card_top))

        # Text block: fade + rise in from 0.5s
        a = ease(clamp01((t - 0.5) / 0.7))
        if a > 0:
            tl = text if a >= 1 else Image.blend(Image.new("RGBA", text.size, (0, 0, 0, 0)), text, a)
            frame.alpha_composite(tl, (0, int(text_top + 24 * (1 - a))))
        proc.stdin.write(frame.convert("RGB").tobytes())
    proc.stdin.close()
    proc.wait()
    return out_path


if __name__ == "__main__":
    for s in sys.argv[1:] or ["feed", "tiktok"]:
        print(render(s))

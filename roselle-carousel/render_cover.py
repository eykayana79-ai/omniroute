"""Static 4:5 cover photo (1080x1350) for the Mekar Raya carousel post.

Usage: python3 render_cover.py
Pink sits in front (centre), blue left, cream right, so the cover shows all 3 colours.
"""
from PIL import Image, ImageDraw, ImageFilter

from render_premium import ASSETS, BORDER, CARD_RATIO, OUT, SIZES, build_text_block, cover

W, H = 1080, 1350
CENTRE_W, SIDE_W = 500, 420
SIDE_OFFSET, SIDE_TILT, SIDE_DROP = 292, 5, 30


def framed_card(path, w):
    h = int(w * CARD_RATIO)
    img = cover(Image.open(path).convert("RGB"), w, h)
    out = Image.new("RGBA", (w + 2 * BORDER, h + 2 * BORDER), (255, 255, 255, 255))
    out.paste(img, (BORDER, BORDER))
    return out


def with_shadow(card, angle):
    pad = 70
    canvas = Image.new("RGBA", (card.width + 2 * pad, card.height + 2 * pad), (0, 0, 0, 0))
    sh = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rectangle([pad, pad + 16, pad + card.width, pad + card.height + 16], fill=(40, 10, 20, 120))
    canvas = Image.alpha_composite(canvas, sh.filter(ImageFilter.GaussianBlur(26)))
    canvas.alpha_composite(card, (pad, pad))
    return canvas.rotate(angle, resample=Image.BICUBIC, expand=True)


def place(base, img, cx, cy):
    base.alpha_composite(img, (int(cx - img.width / 2), int(cy - img.height / 2)))


def main():
    bg = cover(Image.open(ASSETS / "bg_detail.jpg").convert("RGB"), W, H).convert("RGBA")
    frame = Image.alpha_composite(bg, Image.new("RGBA", (W, H), (30, 8, 16, 40)))

    cy = H / 2 - 22
    left = with_shadow(framed_card(ASSETS / "card1.jpg", SIDE_W), SIDE_TILT)
    right = with_shadow(framed_card(ASSETS / "card2.jpg", SIDE_W), -SIDE_TILT)
    centre = with_shadow(framed_card(ASSETS / "card3.jpg", CENTRE_W), 0)
    place(frame, left, W / 2 - SIDE_OFFSET, cy + SIDE_DROP)
    place(frame, right, W / 2 + SIDE_OFFSET, cy + SIDE_DROP)
    place(frame, centre, W / 2, cy)

    cfg = SIZES["feed"]
    centre_h = int(CENTRE_W * CARD_RATIO) + 2 * BORDER
    text = build_text_block(W, cfg)
    frame.alpha_composite(text, (0, int(cy + centre_h / 2 + cfg["text_gap"] - 10)))

    OUT.mkdir(exist_ok=True)
    out = OUT / "roselle_mekar_raya_cover_1080x1350.jpg"
    frame.convert("RGB").save(out, quality=95, subsampling=0)
    print(out)


if __name__ == "__main__":
    main()

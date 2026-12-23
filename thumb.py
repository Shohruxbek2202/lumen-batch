# Muqova 1280x720: eng yaxshi (gorizontal) rasm + 3-5 so'z katta matn (PIL)
import os
from PIL import Image, ImageDraw, ImageFont
from common import FONT_XBOLD, font

def make(assets, text, out, topic="", cover=None):
    src = cover
    flat = [a for k in sorted(assets) for a in assets[k] if a["kind"] == "image" and a.get("file")]
    tw = {w for w in topic.lower().split() if len(w) > 3}  # mavzu so'zlari sarlavhada bo'lgan rasm birinchi
    flat.sort(key=lambda a: -len(tw & set(a["title"].lower().replace("-", " ").split())))
    for a in ([] if src else flat):
        try:
            with Image.open(a["file"]) as im:
                if im.width / im.height >= 1.3 and im.width >= 1280: src = a["file"]; break
        except Exception: pass
    if src:
        im = Image.open(src).convert("RGB"); s = max(1280 / im.width, 720 / im.height)
        im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
        l, t = (im.width - 1280) // 2, (im.height - 720) // 2; im = im.crop((l, t, l + 1280, t + 720))
    else:
        im = Image.new("RGB", (1280, 720), (20, 28, 50))
    ov = Image.new("RGBA", (1280, 720)); d = ImageDraw.Draw(ov)
    for x in range(1280): d.line([(x, 0), (x, 720)], fill=(0, 0, 0, int(200 * max(0, 1 - x / 900))))
    im = Image.alpha_composite(im.convert("RGBA"), ov); d = ImageDraw.Draw(im)
    words = text.upper().split(); size = 150
    while True:
        f = ImageFont.truetype(FONT_XBOLD, size); lines, cur = [], ""
        for w in words:
            t = (cur + " " + w).strip()
            if f.getlength(t) <= 760 or not cur: cur = t
            else: lines.append(cur); cur = w
        lines.append(cur)
        if (len(lines) * size * 1.05 <= 600 and max(f.getlength(l) for l in lines) <= 800) or size <= 60: break
        size -= 6
    y = (720 - len(lines) * size * 1.05) / 2
    for i, l in enumerate(lines):
        d.text((60, y + i * size * 1.05), l, font=f, fill=(255, 212, 0) if i == len(lines) - 1 else "white", stroke_width=7, stroke_fill="black")
    im.convert("RGB").save(out, quality=92)
    return src


def make_sleep(cover, headline, out, label="DOKU ZUM EINSCHLAFEN"):
    """Uyqu kanali muqovasi (kreativ-goya skill): Flow rasmi + chapda krem kursiv/sans/oltin 3 qator + seriya yorlig'i."""
    from PIL import ImageFilter
    S, M = "/System/Library/Fonts/Supplemental/", os.path.expanduser("~/Library/Fonts/")
    CREAM, GOLD, NAVY = (245, 232, 205), (240, 190, 90), (10, 18, 45)
    im = Image.open(cover).convert("RGB").resize((1280, 720), Image.LANCZOS).convert("RGBA")
    ov = Image.new("RGBA", (1280, 720)); d = ImageDraw.Draw(ov)
    for x in range(560): d.line([(x, 0), (x, 720)], fill=(5, 10, 30, int(150 * (1 - x / 560))))
    im = Image.alpha_composite(im, ov)
    fonts = [ImageFont.truetype(font("Georgia Italic.ttf"), 76), ImageFont.truetype(font("Montserrat-Bold.ttf"), 58),
             ImageFont.truetype(font("Montserrat-Bold.ttf"), 58)]
    lines = [(t, f, c) for t, f, c in zip(headline, fonts, (CREAM, CREAM, GOLD)) if t]
    for i, (t, f, c) in enumerate(lines):  # uzun qator 500 px dan oshmasin
        while f.getlength(t) > 500 and f.size > 30: f = ImageFont.truetype(f.path, f.size - 4)
        lines[i] = (t, f, c)
    y0 = 360 - sum(f.size + 14 for _, f, _ in lines) // 2
    sh = Image.new("RGBA", (1280, 720)); ds = ImageDraw.Draw(sh); y = y0
    for t, f, _ in lines: ds.text((70, y), t, font=f, fill=(0, 0, 0, 200)); y += f.size + 14
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(6))); d = ImageDraw.Draw(im); y = y0
    for t, f, c in lines: d.text((70, y), t, font=f, fill=c); y += f.size + 14
    f = ImageFont.truetype(font("Montserrat-Bold.ttf"), 20); w = f.getlength(label)
    d.rounded_rectangle((70, 640, 70 + w + 60, 676), 18, fill=NAVY + (220,), outline=GOLD, width=2)
    d.ellipse((84, 648, 104, 668), fill=GOLD); d.ellipse((90, 646, 110, 666), fill=NAVY + (255,))
    d.text((116, 647), label, font=f, fill=CREAM)
    im.convert("RGB").save(out, quality=92)

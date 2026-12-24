# ffmpeg yig'ish: sahna klipi (rasm -> Ken Burns, video -> trim) + pastki yozuv/bo'lim sarlavhasi (PIL PNG overlay, ffmpeg'da drawtext yo'q) + ovoz -> concat -> loudnorm -16 LUFS; SRT
import json, os, random, subprocess
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from common import CI, FFMPEG, FONT_BOLD, FONT_XBOLD, heavy, probe_duration
VENC = ["-c:v", "libx264", "-preset", "ultrafast", "-tune", "film", "-crf", "23", "-maxrate", "4M", "-bufsize", "8M"] if CI else ["-c:v", "h264_videotoolbox", "-b:v", "6M"]

W, H, FPS, PAD = 1920, 1080, 30, 0.45

def _font(p, size): return ImageFont.truetype(p, size)

def _wrap(text, font, maxw):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if font.getlength(t) <= maxw or not cur: cur = t
        else: lines.append(cur); cur = w
    return lines + [cur]

def caption_png(text, out):
    f = _font(FONT_BOLD, 54)
    lines = _wrap(text, f, 1500)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    lh = 72; bw = max(f.getlength(l) for l in lines); bh = lh * len(lines)
    x0, y1 = 80, H - 90; y0 = y1 - bh
    d.rounded_rectangle([x0 - 28, y0 - 20, x0 + bw + 28, y1 + 12], 10, fill=(0, 0, 0, 150))
    d.rectangle([x0 - 28, y0 - 20, x0 - 20, y1 + 12], fill=(255, 212, 0, 255))
    for i, l in enumerate(lines): d.text((x0, y0 + i * lh), l, font=f, fill="white")
    im.save(out)

def title_png(text, n, out):
    f = _font(FONT_XBOLD, 104); fs = _font(FONT_BOLD, 40)
    lines = _wrap(text.upper(), f, 1500)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 120)); d = ImageDraw.Draw(im)
    lh = 126; y = (H - lh * len(lines)) // 2
    lab = f"CHAPTER {n}"; d.text(((W - fs.getlength(lab)) / 2, y - 70), lab, font=fs, fill=(255, 212, 0, 255))
    for i, l in enumerate(lines):
        d.text(((W - f.getlength(l)) / 2, y + i * lh), l, font=f, fill="white", stroke_width=4, stroke_fill="black")
    im.save(out)

def prep_image(src, out, text=None):
    """Rasm -> 2880x1620 (16:9). Mos nisbat: crop; boshqasi: xiralashtirilgan fon + markazda to'liq rasm. text berilsa — karta."""
    BW, BH = 2880, 1620
    if text:
        im = Image.new("RGB", (BW, BH))
        d = ImageDraw.Draw(im)
        for y in range(BH): d.line([(0, y), (BW, y)], fill=(18 + y // 60, 24 + y // 45, 44 + y // 30))
        f = _font(FONT_XBOLD, 150)
        lines = _wrap(text, f, 2200); y = (BH - 180 * len(lines)) // 2
        for i, l in enumerate(lines): d.text(((BW - f.getlength(l)) / 2, y + i * 180), l, font=f, fill="white")
        im.save(out, quality=90); return
    im = Image.open(src).convert("RGB"); r = im.width / im.height
    if 1.6 <= r <= 1.95:
        s = max(BW / im.width, BH / im.height); im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
        l, t = (im.width - BW) // 2, (im.height - BH) // 2
        im.crop((l, t, l + BW, t + BH)).save(out, quality=90); return
    bg = im.copy(); s = max(BW / bg.width, BH / bg.height)
    bg = bg.resize((round(bg.width * s), round(bg.height * s))); l, t = (bg.width - BW) // 2, (bg.height - BH) // 2
    bg = bg.crop((l, t, l + BW, t + BH)).filter(ImageFilter.GaussianBlur(40)).point(lambda p: int(p * 0.55))
    s = min(BW * 0.94 / im.width, BH * 0.94 / im.height); fg = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    bg.paste(fg, ((BW - fg.width) // 2, (BH - fg.height) // 2)); bg.save(out, quality=90)

def kb_filter(i, frames, seed):
    """Sekin Ken Burns: yo'nalish seed bilan tanlanadi."""
    rnd = random.Random(seed); mode = rnd.randrange(4); n = max(frames, 2)
    zin = "1+0.10*on/%d" % n; zout = "1.10-0.10*on/%d" % n
    z, px, py = [(zin, .5, .5), (zout, .5, .5), (zin, .15, .2), (zin, .85, .8)][mode]
    return (f"[{i}:v]zoompan=z='{z}':x='(iw-iw/zoom)*{px}':y='(ih-ih/zoom)*{py}':d={n}:s={W}x{H}:fps={FPS},"
            f"setsar=1,format=yuv420p")

# uyqu kanallari: yorug' kadr (dengiz, kunduzgi o'rmon) ko'zni qamashtirmasin, tungi kadr deyarli o'zgarmaydi
SLEEP_DIM = "curves=all='0/0 0.25/0.2 0.5/0.33 1/0.55'"

def scene_clip(idx, scene, assets, first_in_section, sec_title, sec_n, audio, out, tmp):
    dur = probe_duration(audio) + PAD
    frames = round(dur * FPS); D = frames / FPS
    k = len(assets); seg = [round(frames * (j + 1) / k) - round(frames * j / k) for j in range(k)]
    cmd = [FFMPEG, "-y", "-v", "error"]; fc = []; ni = 0
    for j, a in enumerate(assets):
        sd = seg[j] / FPS
        if a["kind"] in ("video", "ytvideo"):
            cmd += ["-stream_loop", "-1", "-t", f"{sd:.3f}", "-i", a["file"]]
            fc.append(f"[{ni}:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},setsar=1,format=yuv420p,"
                      f"trim=duration={sd:.3f},setpts=PTS-STARTPTS[v{j}]")
        else:
            img = os.path.join(tmp, f"s{idx:03d}_{j}.jpg")
            prep_image(a.get("file"), img, text=None if a["kind"] != "card" else scene["on_screen"])
            cmd += ["-i", img]
            fc.append(kb_filter(ni, seg[j], idx * 10 + j) + f"[v{j}]")
        ni += 1
    cmd += ["-i", audio]; ai = ni; ni += 1
    cap = os.path.join(tmp, f"cap{idx:03d}.png"); caption_png(scene["on_screen"], cap)
    cmd += ["-loop", "1", "-t", f"{D:.3f}", "-i", cap]; ci = ni; ni += 1
    cap_t = 3.6 if first_in_section else 0.6
    last = "bg"
    fc.append("".join(f"[v{j}]" for j in range(k)) + f"concat=n={k}:v=1:a=0[bg]")
    if os.environ.get("EE_NO_CAPTIONS") == "1": fc.append(f"[bg][{ci}:v]overlay=0:0:enable='0'[o1]")  # uyqu kanallari: yozuvsiz
    else: fc.append(f"[bg][{ci}:v]overlay=0:0:enable='between(t,{cap_t},{max(cap_t + 4, 0):.2f})'[o1]")
    last = "o1"
    if first_in_section:
        tp = os.path.join(tmp, f"title{idx:03d}.png"); title_png(sec_title, sec_n, tp)
        cmd += ["-loop", "1", "-t", f"{D:.3f}", "-i", tp]; ti = ni; ni += 1
        fc.append(f"[o1][{ti}:v]overlay=0:0:enable='between(t,0.2,3.4)'[o2]"); last = "o2"
    dim = SLEEP_DIM + "," if os.environ.get("EE_NO_CAPTIONS") == "1" else ""
    fc.append(f"[{last}]{dim}format=yuv420p[v]")
    fc.append(f"[{ai}:a]apad,atrim=0:{D:.3f},aresample=48000,aformat=channel_layouts=stereo[a]")
    cmd += ["-filter_complex", ";".join(fc), "-map", "[v]", "-map", "[a]", "-t", f"{D:.3f}", "-r", str(FPS),
            *VENC, "-pix_fmt", "yuv420p", "-c:a", "pcm_s16le", out]
    heavy(cmd)
    return D

def _tc(t):
    ms = round(t * 1000); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

def cues(narration, words, offset, D):
    toks = narration.split()
    txt = toks if len(toks) == len(words) else [w["w"] for w in words]
    out, cur = [], []
    def flush():
        if cur:
            out.append((offset + words[cur[0]]["t"], offset + words[cur[-1]]["t"] + words[cur[-1]]["d"], " ".join(txt[i] for i in cur)))
            cur.clear()
    for i, w in enumerate(txt):
        cur.append(i)
        s = " ".join(txt[j] for j in cur)
        if (len(s) >= 38 and len(cur) >= 4) or (w[-1:] in ".?!" and len(cur) >= 3) or (w[-1:] in ",;:" and len(s) >= 28) or len(s) > 60:
            flush()
    flush()
    return out

def render_bolak(sc, flat, assets, audio_dir, workdir, k, n):
    """Har n-sahnani yasaydi (k dan boshlab): parallel mashinalar uchun. Keyin build() tayyor kliplarni qayta yasamaydi."""
    tmp = os.path.join(workdir, "clips"); os.makedirs(tmp, exist_ok=True)
    for idx in range(k, len(flat), n):
        si, first, scene = flat[idx]; clip = os.path.join(tmp, f"scene{idx:03d}.mov")
        if not os.path.exists(clip):
            scene_clip(idx, scene, assets[idx], first, sc["sections"][si]["title"], si + 1, os.path.join(audio_dir, f"s{idx:03d}.mp3"), clip + ".tmp.mov", tmp); os.replace(clip + ".tmp.mov", clip)
        print(f"  [bolak {k + 1}/{n}] {idx + 1}/{len(flat)} sahna", flush=True)

def build(sc, flat, assets, audio_dir, workdir, final):
    tmp = os.path.join(workdir, "clips"); os.makedirs(tmp, exist_ok=True)
    t0, clips, srt, chapters = 0.0, [], [], []
    for idx, (si, first, scene) in enumerate(flat):
        clip = os.path.join(tmp, f"scene{idx:03d}.mov")
        a = os.path.join(audio_dir, f"s{idx:03d}.mp3")
        if not os.path.exists(clip):
            scene_clip(idx, scene, assets[idx], first, sc["sections"][si]["title"], si + 1, a, clip, tmp)
        D = probe_duration(clip)
        if first: chapters.append((t0, sc["sections"][si]["title"]))
        for s, e, text in cues(scene["narration"], json.load(open(os.path.join(audio_dir, f"s{idx:03d}.json"))), t0, D):
            srt.append((s, min(e + 0.15, t0 + D), text))
        clips.append(clip); t0 += D
        print(f"  [assemble] {idx+1}/{len(flat)} sahna", flush=True)
    lst = os.path.join(workdir, "concat.txt"); open(lst, "w").write("".join(f"file '{c}'\n" for c in clips))
    raw = os.path.join(workdir, "concat.mov")
    heavy([FFMPEG, "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", raw])
    heavy([FFMPEG, "-y", "-v", "error", "-i", raw, "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
           "-movflags", "+faststart", final])
    os.remove(raw)
    with open(final.rsplit(".", 1)[0] + ".srt", "w", encoding="utf-8") as f:
        for n, (s, e, t) in enumerate(srt, 1):
            if n < len(srt): e = min(e, srt[n][0] - 0.01)  # keyingi kue bilan ustma-ust tushmasin
            t2 = t if len(t) <= 42 else (lambda p: t[:p] + "\n" + t[p + 1:])(t.rfind(" ", 0, len(t) // 2 + 6))
            f.write(f"{n}\n{_tc(s)} --> {_tc(e)}\n{t2}\n\n")
    return t0, chapters

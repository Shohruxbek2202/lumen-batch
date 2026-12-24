"""Bo'lib render qilingan video bitta mashinadagisi bilan bir xilmi: sahnalar soni, davomiylik, kadrlar. python test_bolak.py"""
import json, os, shutil, subprocess, tempfile
import assemble as A, script
from common import FFMPEG, probe_duration
D = tempfile.mkdtemp(); au = D + "/audio"; os.makedirs(au)
sc = dict(sections=[dict(title="Bir", scenes=[dict(narration="one two three", on_screen="A") for _ in range(3)]), dict(title="Ikki", scenes=[dict(narration="four five six", on_screen="B") for _ in range(2)])]); flat = script.flat(sc)
for i, _ in enumerate(flat):
    subprocess.run([FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i", f"sine=f={300 + i * 90}:d={0.8 + i * .1}", f"{au}/s{i:03d}.mp3"], check=True); json.dump([dict(w=w, t=k * .2, d=.2) for k, w in enumerate("abc")], open(f"{au}/s{i:03d}.json", "w"))
ast = {i: [dict(kind="card", src="card", id=str(i), file=None)] for i in range(len(flat))}
def yig(nom, n):
    w = f"{D}/{nom}"; os.makedirs(w)
    for k in range(n): A.render_bolak(sc, flat, ast, au, w, k, n)
    if n: A.scene_clip = lambda *a: (_ for _ in ()).throw(AssertionError("tayyor sahna qayta yasaldi"))
    d, ch = A.build(sc, flat, ast, au, w, w + "/video.mp4"); assert abs(d - probe_duration(w + "/video.mp4")) < .2
    return round(d, 2), ch, open(w + "/video.srt").read(), subprocess.run([FFMPEG, "-v", "error", "-i", w + "/video.mp4", "-map", "0:v", "-vf", "scale=64:36,format=gray", "-f", "rawvideo", "-"], capture_output=True).stdout
a, b = yig("butun", 0), yig("bolak", 3); assert a[:3] == b[:3] and len(a[3]) == len(b[3]) and sum(abs(x - y) for x, y in zip(a[3], b[3])) / len(a[3]) < 2
shutil.rmtree(D); print("OK", a[0], "s")

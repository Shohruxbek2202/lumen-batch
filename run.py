# Asosiy yurgizuvchi: mavzu -> tadqiqot -> ssenariy -> ovoz -> kadrlar -> yig'ish -> muqova -> (faqat --upload) YouTube PRIVATE
# python run.py p1 [--minutes 3] [--topic "..."] [--upload] [--publish-at 2026-12-25T13:00:00Z]
import argparse, json, os, time
import common, topics, research, script, tts, media, assemble, thumb, upload

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("channel"); ap.add_argument("--minutes", type=float); ap.add_argument("--topic")
    ap.add_argument("--upload", action="store_true", help="faqat shu bilan yuklanadi (PRIVATE)")
    ap.add_argument("--no-upload", action="store_true"); ap.add_argument("--publish-at", help="RFC3339 UTC; berilmasa publishAt yo'q")
    ap.add_argument("--tayyorla", action="store_true", help="kadrlargacha tayyorlab to'xtaydi (render parallel mashinalarda)")
    ap.add_argument("--bolak", help="k/n: faqat o'z sahnalarini yasaydi, masalan 0/5")
    a = ap.parse_args()
    ch = common.channel(a.channel); minutes = a.minutes or ch["minutes"]
    if a.upload and not a.no_upload and not a.bolak: upload.check_long(ch, minutes)
    N, t_all = 8, time.time()
    def ok(n, msg): print(f"{n}/{N} OK {msg}  [{time.time() - t_all:.0f}s]", flush=True)

    topic = a.topic or topics.next_topic(ch)
    wd = os.path.join(common.ROOT, "work", ch["name"], common.slugify(topic)); os.makedirs(wd, exist_ok=True)
    P = lambda n: os.path.join(wd, n)
    ok(1, f"mavzu: {topic}")

    if ch.get("thumb_style") == "sleep": os.environ["EE_NO_CAPTIONS"] = "1"
    if a.bolak:
        k, n = map(int, a.bolak.split("/")); sc = json.load(open(P("script.json")))
        f = script.flat(sc); tts.run([(f"s{i:03d}", f[i][2]["narration"]) for i in range(k, len(f), n)], P("audio"), ch["voice"], ch.get("rate", "-4%"))  # ovoz ham bo'linadi: Edge TTS bitta IP'ni sekinlashtiradi
        return assemble.render_bolak(sc, f, {int(i): x for i, x in json.load(open(P("assets.json"))).items()}, P("audio"), wd, k, n)

    if not os.path.exists(P("research.json")):
        research.run(topic, ch["wiki_lang"], P("research.json"), maxchars=14000 if minutes >= 10 else 7000)
    ok(2, "research.json")

    sc = json.load(open(P("script.json"))) if os.path.exists(P("script.json")) else script.build(topic, ch, minutes, P("research.json"), P("script.json"))
    flat = script.flat(sc)
    ok(3, f"script.json: {len(sc['sections'])} bo'lim, {len(flat)} sahna, {sum(len(x['narration'].split()) for _, _, x in flat)} so'z")

    if not a.tayyorla: tts.run([(f"s{i:03d}", x["narration"]) for i, (_, _, x) in enumerate(flat)], P("audio"), ch["voice"], ch.get("rate", "-4%"))
    ok(4, "ovoz")

    os.environ["EE_YT_TOKEN"] = ch["token"]
    media.AMBIENT[:] = ch.get("ambient") or []  # uyqu kanallari: fon videolari
    assets = {int(i): x for i, x in json.load(open(P("assets.json"))).items()} if os.path.exists(P("assets.json")) else {}
    if len(assets) != len(flat) or any(x.get("file") and not os.path.exists(x["file"]) for q in assets.values() for x in q):
        assets = media.find([(i, x) for i, (_, _, x) in enumerate(flat)], P("media"), topic)
        media.credits(assets, P("research.json"), P("credits.json"))
        json.dump(assets, open(P("assets.json"), "w"))
    cnt = {}
    for lst in assets.values():
        for x in lst: cnt[x["src"]] = cnt.get(x["src"], 0) + 1
    ok(5, f"kadrlar {cnt}")
    if a.tayyorla:
        open(os.path.join(common.ROOT, "work", "mavzu.txt"), "w").write(topic); return

    final = P("video.mp4"); t0 = time.time()
    if not os.path.exists(final):
        os.environ["EE_NO_CAPTIONS"] = "1" if ch.get("thumb_style") == "sleep" else "0"
        dur, chapters = assemble.build(sc, flat, assets, P("audio"), wd, final)
        json.dump({"dur": dur, "chapters": chapters, "render_s": round(time.time() - t0)}, open(P("assemble.json"), "w"))
    info = json.load(open(P("assemble.json")))
    ok(6, f"video.mp4 {info['dur']/60:.1f} daq, render {info['render_s']}s")

    cov = next((f for e in ("jpg", "jpeg", "png", "webp") for f in [os.path.join(common.ROOT, "covers", ch["name"], f"{common.slugify(topic)}.{e}")] if os.path.exists(f)), None)
    pj = os.path.join(common.ROOT, "covers", ch["name"], "prompts.json")
    hl = next((r.get("headline") for r in (json.load(open(pj)) if os.path.exists(pj) else []) if r["slug"] == common.slugify(topic)), None)
    if cov and hl and ch.get("thumb_style") == "sleep": thumb.make_sleep(cov, hl, P("thumb.jpg"), label=ch.get("thumb_label", "DOKU ZUM EINSCHLAFEN"))  # kreativ-goya uslubi
    else: thumb.make(assets, sc["thumb_text"], P("thumb.jpg"), topic, cover=cov)  # Flow'da oldindan yasalgan rasm bo'lsa — o'sha
    desc = upload.build_description(sc, info["chapters"], P("credits.json")); open(P("description.txt"), "w", encoding="utf-8").write(desc)
    ok(7, "thumb.jpg, description.txt")

    if a.upload and not a.no_upload:
        vid = upload.run(ch, wd, sc, final, P("thumb.jpg"), P("video.srt"), desc, "private", a.publish_at)
        json.dump({"id": vid, "publish_at": a.publish_at}, open(P("uploaded.json"), "w"))
        topics.mark_used(ch, topic); ok(8, f"yuklandi PRIVATE https://youtu.be/{vid}")
    else:
        ok(8, "yuklash o'tkazildi (--upload yo'q)")
    print(wd)

if __name__ == "__main__":
    main()

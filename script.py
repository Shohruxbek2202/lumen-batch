# Ssenariy: research.json -> outline -> bo'limma-bo'lim sahnalar (narration, visual_query, on_screen, fact_source_url) -> script.json
import json, os, re
from common import llm_json

WPM = 140


def _split_long(scenes, maxw=70):
    """LLM sahnani ko'pincha 80+ so'z yozadi — gaplar bo'yicha ~45 so'zli bo'laklarga ajratamiz (vizual so'rovlar takrorlanadi)."""
    out = []
    for x in scenes:
        if not isinstance(x, dict) or _words(x.get("narration", "")) <= maxw:
            out.append(x); continue
        sents, cur = re.split(r"(?<=[.!?])\s+", x["narration"].strip()), []
        for snt in sents:
            if cur and _words(" ".join(cur + [snt])) > 45:
                out.append({**x, "narration": " ".join(cur)}); cur = []
            cur.append(snt)
        if cur and _words(" ".join(cur)) < 12 and out and out[-1] is not x:
            out[-1] = {**out[-1], "narration": out[-1]["narration"] + " " + " ".join(cur)}
        elif cur: out.append({**x, "narration": " ".join(cur)})
    return out

def _words(s): return len(s.split())

def build(topic, ch, minutes, research_path, out):
    R = json.load(open(research_path))
    urls = [a["url"] for a in R["articles"]]
    src = "\n\n".join(f"[SOURCE {a['url']}]\n{a['text']}" for a in R["articles"])
    total = int(minutes * WPM)
    nsec = max(3, min(45, -(-total // 260)))  # bo'lim ~260 so'z: LLM uzun bo'limni qisqa yozib qo'yadi
    sysmsg = (f"You write narration for a TV documentary. Style: {ch['style']} Language: {ch['lang']}. "
              "Use ONLY facts found in the provided sources; never invent dates, numbers or quotes. "
              "No filler like 'In this video'. Spoken text only: no stage directions, no markdown.")

    def ok_outline(o):
        assert o["title"] and o["summary"] and 3 <= _words(o["thumb_text"]) <= 5, "thumb_text 3-5 words"
        assert len(o["sections"]) >= 3 and all(s.get("title") and s.get("focus") for s in o["sections"])
    Q = out + ".qism"  # LLM limiti yarmida tugasa, yozilgan boblar yo'qolmasin
    P = json.load(open(Q)) if os.path.exists(Q) else {}
    outline = P.get("outline") or llm_json(
        f"Topic: {topic}\n\nSOURCES:\n{src}\n\nPlan a documentary of {nsec} sections (a hook section first, an ending section last). "
        "Return JSON: {\"title\": catchy YouTube title <=90 chars, \"summary\": 2-3 sentence description, "
        "\"thumb_text\": 3-5 word punchy thumbnail text, \"tags\": [8 tags], "
        "\"sections\": [{\"title\": short chapter title, \"focus\": what facts this section covers}]}",
        ok_outline, sysmsg)
    secs = outline["sections"][:nsec]
    per = total // len(secs)
    out_secs = P.get("secs", []); done = [x["title"] for x in out_secs]
    for i, s in enumerate(secs):
        if i < len(out_secs): continue
        def ok_sec(o, per=per):
            sc = o["scenes"] = _split_long(o["scenes"])
            for x in sc:  # kichik nuqsonlarni rad etmay tuzatamiz (LLM chaqiruvini tejaydi)
                if isinstance(x, dict):
                    if isinstance(x.get("visual_query"), str): x["visual_query"] = [x["visual_query"]]
                    x["visual_query"] = [q for q in (x.get("visual_query") or []) if isinstance(q, str) and q][:4]
                    cap = " ".join(str(x.get("on_screen") or "").split()[:6])
                    if not cap and x["visual_query"]: cap = " ".join(x["visual_query"][0].split()[:6])
                    x["on_screen"] = cap
            while len(sc) > 1 and sum(_words(x["narration"]) for x in sc if isinstance(x, dict)) > 1.6 * per:
                sc.pop()  # juda uzun bo'lsa oxirgi sahnalarni tashlaymiz
            assert len(sc) >= 1, "kam sahna"
            for x in sc:
                assert 12 <= _words(x["narration"]) <= 80, f"narration uzunligi {_words(x['narration'])}"
                assert 1 <= len(x["visual_query"]) <= 4 and all(isinstance(q, str) and q for q in x["visual_query"])
                assert 1 <= _words(x["on_screen"]) <= 6, "on_screen <=6 so'z"
            assert sum(_words(x["narration"]) for x in sc) <= 1.6 * per, "juda uzun"
        o = llm_json(
            f"Topic: {topic}\nFull outline: {[x['title'] for x in secs]}\nWrite section {i+1}/{len(secs)}: \"{s['title']}\" - {s['focus']}\n"
            f"Already told (do not repeat): {done}\n\nSOURCES:\n{src}\n\n"
            f"Write about {per} words of narration split into scenes of 25-45 words each. For each scene give: "
            "\"narration\" (spoken text), \"visual_query\" (2-3 SHORT English image-search queries naming concrete things "
            "visible on screen, e.g. 'Alexander Graham Bell portrait', 'telephone patent drawing 1876'), "
            "\"on_screen\" (<=6 words caption, e.g. a name, date or place), \"fact_source_url\" (one of the SOURCE urls). "
            "Return JSON {\"scenes\": [{\"narration\": \"...\", \"visual_query\": [\"...\", \"...\"], \"on_screen\": \"...\", \"fact_source_url\": \"...\"}]} (each scene is an OBJECT, not a string)", ok_sec, sysmsg)
        # LLM bo'limni ko'pincha qisqa yozadi — yetguncha davomini so'raymiz (≤3 marta)
        for _ in range(3):
            have = sum(_words(x["narration"]) for x in o["scenes"])
            if have >= 0.8 * per: break
            told = " ".join(x["narration"] for x in o["scenes"])
            more = llm_json(
                f"Topic: {topic}\nSection \"{s['title']}\" - {s['focus']}\nNarration so far (continue it, never repeat it):\n{told}\n\n"
                f"SOURCES:\n{src}\n\nWrite about {per - have} MORE words continuing this section with NEW facts from the sources, "
                "same scene format (narration, visual_query, on_screen, fact_source_url). Return JSON {\"scenes\": [{\"narration\": \"...\", \"visual_query\": [\"...\", \"...\"], \"on_screen\": \"...\", \"fact_source_url\": \"...\"}]} (each scene is an OBJECT, not a string)",
                lambda m: ok_sec(m, per=max(per - have, 60)), sysmsg)
            o["scenes"] += more["scenes"]
        for x in o["scenes"]:
            if x.get("fact_source_url") not in urls: x["fact_source_url"] = urls[0]
        out_secs.append({"title": s["title"], "scenes": o["scenes"]})
        done.append(s["title"])
        json.dump({"outline": outline, "secs": out_secs}, open(Q, "w"), ensure_ascii=False)
        print(f"  bo'lim {i+1}/{len(secs)}: {len(o['scenes'])} sahna", flush=True)
    sc = {"topic": topic, "title": outline["title"][:100], "summary": outline["summary"], "thumb_text": outline["thumb_text"],
          "tags": outline.get("tags", [])[:15], "sections": out_secs}
    json.dump(sc, open(out, "w"), indent=1, ensure_ascii=False)
    if os.path.exists(Q): os.remove(Q)
    return sc

def flat(sc):
    """[(bo'lim_idx, bo'limning_birinchisi, sahna)]"""
    return [(si, k == 0, x) for si, s in enumerate(sc["sections"]) for k, x in enumerate(s["scenes"])]

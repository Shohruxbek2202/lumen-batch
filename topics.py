# Kanalga 30 ta takrorsiz mavzu (LLM) -> state/topics_<kanal>.json; ishlatilganlar belgilanadi
import json, os
from common import ROOT, llm_json

def path(ch): return os.path.join(ROOT, "state", f"topics_{ch['name']}.json")

def load(ch):
    return json.load(open(path(ch))) if os.path.exists(path(ch)) else []

def generate(ch, n=30):
    have = [t["title"] for t in load(ch)]
    def ok(o):
        assert isinstance(o.get("topics"), list) and len(o["topics"]) >= n // 2 and all(isinstance(t, str) for t in o["topics"])
    o = llm_json(f"Channel direction: {ch['direction']}\nLanguage of titles: {ch['lang']}.\n"
                 f"Give {n} distinct, specific documentary video topics (each a concrete story, 3-9 words). "
                 f"Do NOT repeat: {have[:60]}\nReturn JSON {{\"topics\": [\"...\"]}}", ok)
    seen = {t.lower() for t in have}
    new = [{"title": t.strip(), "used": False} for t in o["topics"] if t.strip().lower() not in seen]
    json.dump(load(ch) + new, open(path(ch), "w"), indent=1, ensure_ascii=False)
    return len(new)

def next_topic(ch):
    if not any(not t["used"] for t in load(ch)):
        generate(ch)
    free = [t["title"] for t in load(ch) if not t["used"]]
    from common import slugify
    cov = os.path.join(ROOT, "covers", ch["name"])
    has = [t for t in free if any(os.path.exists(os.path.join(cov, f"{slugify(t)}.{e}")) for e in ("jpg", "png", "webp"))]
    return (has or free)[0]  # muqovasi tayyor mavzu birinchi

def mark_used(ch, title):
    ts = load(ch)
    for t in ts:
        if t["title"] == title: t["used"] = True
    json.dump(ts, open(path(ch), "w"), indent=1, ensure_ascii=False)

if __name__ == "__main__":
    import sys; from common import channel
    print(generate(channel(sys.argv[1])), "yangi mavzu")

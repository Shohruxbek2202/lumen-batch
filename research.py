# Wikipedia REST/API (til bo'yicha): mavzu bo'yicha 1-3 maqola matni + URL -> research.json
import json, requests
from common import UA, llm_json

def run(topic, lang, out, n=3, maxchars=7000):
    api = f"https://{lang}.wikipedia.org/w/api.php"
    H = {"User-Agent": UA}
    hits = requests.get(api, params={"action": "query", "list": "search", "srsearch": topic, "srlimit": n + 2,
                                     "format": "json"}, headers=H, timeout=30).json()["query"]["search"]
    if len(topic.split()) > 1:  # sarlavha she'riy bo'ladi: maqola nomlarini model aytadi, qidiruv tasdiqlaydi
        try:
            q = llm_json(f'Documentary topic: "{topic}". Give 3 exact titles of existing {lang}.wikipedia.org articles that cover its factual core, most important first. Return JSON {{"titles": ["..."]}}', tries=2)["titles"]
            for t in reversed([str(x) for x in q][:3]):
                r = requests.get(api, params={"action": "query", "list": "search", "srsearch": t, "srlimit": 1, "format": "json"}, headers=H, timeout=30).json()["query"]["search"]
                hits = r + [h for h in hits if h["pageid"] not in {x["pageid"] for x in r}]
        except Exception as e: print(f"  [research] maqola nomlari: {str(e)[:80]}", flush=True)
    arts = []
    for h in hits:
        if len(arts) >= n: break
        d = requests.get(api, params={"action": "query", "prop": "extracts|info", "explaintext": 1, "inprop": "url",
                                      "pageids": h["pageid"], "format": "json"}, headers=H, timeout=30).json()
        p = d["query"]["pages"][str(h["pageid"])]
        text = (p.get("extract") or "").strip()
        if len(text) < 800: continue
        arts.append({"title": p["title"], "url": p["fullurl"], "text": text[:maxchars]})
    assert arts, f"Wikipedia'da maqola topilmadi: {topic}"
    json.dump({"topic": topic, "articles": arts}, open(out, "w"), indent=1, ensure_ascii=False)
    return arts

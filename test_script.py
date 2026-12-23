# script.build tekshiruvi: LLM yarmida to'xtasa davom etadi, ro'yxat ko'rinishidagi JSON qabul qilinadi: python test_script.py
import json, os, tempfile
import common, script
assert common._parse('[{"narration":"a"}]') == {"scenes": [{"narration": "a"}]} and common._parse('JSON {"a":1} x') == {"a": 1}
d = tempfile.mkdtemp(); R, S = d + "/r.json", d + "/s.json"; json.dump({"articles": [{"url": "u", "text": "t"}]}, open(R, "w"))
n = []
def soxta(p, v=None, s=None, **k):
    n.append(1)
    if len(n) == 3: raise RuntimeError("limit")
    o = {"title": "T", "summary": "S", "thumb_text": "bir ikki uch", "sections": [{"title": f"b{i}", "focus": "f"} for i in range(3)]} if "Plan a documentary" in p else \
        {"scenes": [{"narration": "soz " * 45, "visual_query": ["x"], "on_screen": "y", "fact_source_url": "u"} for _ in range(7)]}
    v(o); return o
script.llm_json = soxta; ch = {"style": "", "lang": "en"}
try: script.build("T", ch, 5, R, S); assert 0
except RuntimeError: pass
assert len(json.load(open(S + ".qism"))["secs"]) == 1 and not os.path.exists(S)
sc = script.build("T", ch, 5, R, S)
assert [x["title"] for x in sc["sections"]] == ["b0", "b1", "b2"] and len(n) == 5 and not os.path.exists(S + ".qism")
print("OK")

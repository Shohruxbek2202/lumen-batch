"""LLM tartibi: bepul birinchi, Claude faqat ikkinchi aylanada va kunlik chegarada. python test_llm.py"""
import os, sys, types, tempfile, json
os.environ["HOME"] = tempfile.mkdtemp(); os.environ["CHATGPT"] = "0"; import common as C
C.time.sleep = lambda s: None; y = []
def xato(n):
    def f(*a, **k): y.append(n); raise RuntimeError("429")
    return f
fl = types.SimpleNamespace(available=lambda: True, chat=lambda *a, **k: (y.append("bepul"), '{"a":1}')[1]); sys.modules["free_llm"] = fl
C._gemini = xato("gemini"); C._claude = lambda p, s: (y.append("claude"), '{"a":2}')[1]
assert C.llm_json("x") == {"a": 1} and y == ["bepul"]
fl.chat = xato("bepul"); y.clear(); assert C.llm_json("x") == {"a": 2} and y == ["bepul", "bepul", "gemini"] * 2 + ["claude"]
os.environ["EE_CLAUDE_KUN"] = "1"; y.clear()
try: C.llm_json("x", tries=2); raise SystemExit("chegara ishlamadi")
except RuntimeError as e: assert "claude" not in y and "chegara" in str(e)
print("OK")

# Umumiy yordamchilar: yo'llar, .env, LLM (bepul zanjir + Gemini zaxira) -> tekshirilgan JSON, subprocess (yengil)
import json, os, re, subprocess, sys, time, urllib.request
from pathlib import Path
import yaml

ROOT = os.path.dirname(os.path.abspath(__file__))
import shutil
CI = sys.platform != "darwin"  # GitHub Actions (Linux) yoki Mac
FFMPEG = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
FFPROBE = shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"
YENGIL = os.path.expanduser("~/.local/bin/yengil")

def font(name):
    """Shriftni Mac papkalaridan, bo'lmasa repo fonts/ dan topadi."""
    for d in ("~/Library/Fonts", "/System/Library/Fonts/Supplemental", os.path.join(ROOT, "fonts")):
        p = os.path.join(os.path.expanduser(d), name)
        if os.path.exists(p): return p
    raise FileNotFoundError(name)

FONT_BOLD = font("Montserrat-Bold.ttf")      # drawtext yo'q (ffmpeg freetype'siz) -> PIL
FONT_XBOLD = font("Montserrat-ExtraBold.ttf")
UA = "explainer-engine/0.1 (educational documentary pipeline)"
sys.path.insert(0, os.path.expanduser("~/dev/shorts-control-hub"))
FREE_MODELS = os.environ.get("EE_FREE_MODELS", "gpt-oss-20b,gpt-oss-120b").split(",")  # 2026-12-23 sinov: "auto" sahnalarni matn qilib qaytaradi; bu ikkisi JSON aniq


def env(key, files=("~/dev/shorts-control-hub/.env", "~/dev/channel-shorts-pipeline/.env")):
    if os.environ.get(key):
        return os.environ[key]
    for f in files:
        try:
            for line in open(os.path.expanduser(f), encoding="utf-8"):
                if line.startswith(key + "="):
                    return line.split("=", 1)[1].strip().strip('"')
        except OSError:
            pass
    return None


def channel(name):
    cfg = yaml.safe_load(open(os.path.join(ROOT, "config", "channels.yaml"), encoding="utf-8"))
    if name not in cfg:
        raise SystemExit(f"kanal yo'q: {name} ({', '.join(cfg)})")
    c = cfg[name]; c["name"] = name
    c["token"] = os.environ.get("EE_TOKEN_FILE") or os.path.expanduser(c["token"])  # CI: secret'dan yozilgan fayl
    return c


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:60]


def heavy(cmd, **kw):
    """Og'ir buyruq faqat yengil orqali (bir vaqtda 1 ta, RAM kutadi, past ustuvorlik)."""
    pre = [YENGIL] if os.path.exists(YENGIL) else []  # CI'da yengil yo'q
    r = subprocess.run(pre + [str(c) for c in cmd], capture_output=True, text=True, **kw)
    if r.returncode:
        raise RuntimeError(f"{cmd[0]} xato: {r.stderr[-600:]}")
    return r


def probe_duration(path):
    r = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                       capture_output=True, text=True)
    return float(r.stdout.strip())


def _gemini(prompt, system, temperature):
    key = env("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY yo'q")
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": temperature}}
    if system:
        body["systemInstruction"] = {"parts": [{"text": system}]}
    err = None
    for model in (os.environ.get("GEMINI_MODEL", "gemini-2.5-flash"), "gemini-2.5-flash-lite", "gemini-flash-latest"):  # 503 bo'lsa keyingisi
        req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}",
                                     json.dumps(body).encode(), {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                return json.load(r)["candidates"][0]["content"]["parts"][0]["text"]
        except Exception as e:
            err = e
    raise err


def _parse(text):
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    if text.startswith("["):  # bepul modellar ba'zan {"scenes": [...]} o'rniga ro'yxatning o'zini beradi
        return {"scenes": json.JSONDecoder().raw_decode(text)[0]}
    if not text.startswith("{"):  # ChatGPT web innerText: "JSON / Copy code" yorliqlari bilan keladi
        text = text[text.find("{"):]
    return json.JSONDecoder().raw_decode(text)[0]  # JSON'dan keyingi ortiqcha matnni tashlaydi ("Extra data")


_CG_DEAD = False  # kengaytma uzilsa har chaqiruv 600 s kutmasin


def _chatgpt(prompt, system):
    """ChatGPT web (asosiy Chrome, Playwright MCP Bridge) (ixtiyoriy lokal modul)."""
    sys.path.insert(0, os.path.expanduser(os.environ.get("CHATGPT_DIR", "~/.cg")))
    os.environ.setdefault("CHATGPT_ENV", str(Path(__file__).parent / ".chatgpt.env"))  # o'z suhbatimiz
    os.environ.setdefault("CHATGPT_TIMEOUT", "180")
    import chatgpt
    global _CG_DEAD
    if _CG_DEAD: raise RuntimeError("ChatGPT ko'prigi uzilgan (shu jarayonda o'tkazib yuboriladi)")
    try:
        out = chatgpt.ask(f"{system or ''}\n\n{prompt}\n\nReply with ONLY the JSON object, no explanation.")
    except Exception:
        _CG_DEAD = True; raise
    if out.startswith("ERR:"):
        raise RuntimeError(out)
    return out


def _claude_ruxsat():
    """Claude faqat zaxira: kuniga ko'pi bilan EE_CLAUDE_KUN ta chaqiruv (hamma kanal birga)."""
    f = os.path.expanduser("~/.cache/ee_claude_kun.json"); kun = time.strftime("%Y-%m-%d")
    try: n = json.load(open(f)).get(kun, 0)
    except (OSError, ValueError): n = 0
    if n >= int(os.environ.get("EE_CLAUDE_KUN", "30")): raise RuntimeError("Claude kunlik chegarasi tugadi")
    os.makedirs(os.path.dirname(f), exist_ok=True); json.dump({kun: n + 1}, open(f, "w"))


def _claude(prompt, system):
    """Claude Code CLI (obuna limiti, API pul emas) — kuniga ~1 video uchun yetadi."""
    import subprocess
    # MCP/skill/CLAUDE.md yuklanmasin: ularsiz 527 000 o'rniga ~700 token (2026-12-24 o'lchandi)
    r = subprocess.run(["claude", "-p", "--model", os.environ.get("EE_CLAUDE_MODEL", "haiku"), "--tools", "",
                        "--setting-sources", "", "--strict-mcp-config", "--disable-slash-commands", "--no-session-persistence",
                        "--system-prompt", system or "You are a precise JSON generator."],
                       input=f"{prompt}\n\nReply with ONLY the JSON object, no explanation.",
                       capture_output=True, text=True, timeout=600, cwd="/tmp")
    if r.returncode or not r.stdout.strip():
        raise RuntimeError(f"claude CLI: {(r.stderr or r.stdout)[:200]}")
    return r.stdout


def llm_json(prompt, validate=None, system=None, temperature=0.7, tries=8):
    """Bepul LLM (free_llm.py) -> Gemini REST; JSON tahlil + validate(obj) (xato bo'lsa Exception) bilan qayta urinadi."""
    last = None
    for i in range(tries):
        outs = []
        if os.environ.get("CHATGPT", "1") == "1":  # 2026-12-22: ChatGPT web birinchi (bepul API limitlari tez tugaydi)
            outs.append(lambda: _chatgpt(prompt, system))
        try:
            import free_llm
            if free_llm.available():
                def _fl(m):
                    os.environ["FREELLMAPI_MODEL"] = m
                    return free_llm.chat(prompt, system, json_mode=True, temperature=temperature)
                for m in FREE_MODELS:  # bitta model limitga ursa keyingisi
                    outs.append(lambda m=m: _fl(m))
        except Exception:
            pass
        outs.append(lambda: _gemini(prompt, system, temperature))
        if i and os.environ.get("EE_CLAUDE", "1") == "1":  # 2026-12-24 Shohrux: Claude kam ishlatilsin, faqat bepullari bir aylana yiqilsa
            outs.append(lambda: (_claude_ruxsat(), _claude(prompt, system))[1])
        for fn in outs:
            try:
                obj = _parse(fn())
                if validate:
                    validate(obj)
                return obj
            except Exception as e:
                last = e
                print(f"  [llm] urinish {i+1}: {str(e)[:120]}", flush=True)
        time.sleep(min(60, 8 * (i + 1)))  # internet/limit uzilishlarida ~5 daq kutadi
    raise RuntimeError(f"LLM JSON bermadi: {last}")

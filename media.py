# Sahna uchun kadr qidiruvi: Openverse -> Wikimedia Commons -> Pixabay video -> NASA -> YouTube CC BY; litsenziya filtri + credits.json
import hashlib, html, json, os, re, threading, time
from concurrent.futures import ThreadPoolExecutor
import requests
from PIL import Image
from common import UA, env, heavy, ROOT

H = {"User-Agent": UA}
MIN_W = 1280
CACHE = os.path.join(ROOT, "work", "_cache")
_dead = set()          # shu run'da limit/xato bergan manbalar
_last = {}             # manba -> oxirgi so'rov vaqti (sekinlatish)
AMBIENT = [q for q in os.environ.get("EE_AMBIENT", "").split("|") if q]  # run.py kanal sozlamasidan
YT_CAP = 3             # bitta videoga ko'pi bilan shuncha YouTube CC klip
SPACE = re.compile(r"nasa|space|moon|apollo|rocket|satellite|planet|earth|mars|orbit|astronaut|telescope|galaxy|sun\b|solar|comet", re.I)

# --- litsenziya: faqat PD / CC0 / CC BY / CC BY-SA / Pixabay / NASA ---
def license_ok(lic):
    l = (lic or "").lower().replace("_", "-")
    if re.search(r"(^|[\s-])(nc|nd)([\s-]|$)", l) or "noncommercial" in l or "no derivatives" in l:
        return False
    return bool(re.search(r"cc0|pdm|public domain|\bpd\b|^pd|^by(-sa)?\b|cc by|pixabay|nasa|attribution", l))

_lk = threading.Lock()

def _get(src, url, params=None, gap=1.0):
    with _lk:  # parallel sahnalarda ham har manbaga gap saqlanadi
        t = max(time.time(), _last.get(src, 0) + gap)
        _last[src] = t
    if t > time.time(): time.sleep(t - time.time())
    return requests.get(url, params=params, headers=H, timeout=40)

def _cached(src, key, fn):
    os.makedirs(CACHE, exist_ok=True)
    p = os.path.join(CACHE, f"{src}_{hashlib.md5(key.encode()).hexdigest()[:12]}.json")
    if os.path.exists(p): return json.load(open(p))
    v = fn()
    if v is not None: json.dump(v, open(p, "w"))
    return v or []

# --- manbalar: har biri nomzodlar ro'yxati qaytaradi ---
def openverse(q):
    def go():
        r = _get("openverse", "https://api.openverse.org/v1/images/",
                 {"q": q, "license": "by,by-sa,cc0,pdm", "page_size": 20, "size": "large", "mature": "false"}, gap=1.5)
        if r.status_code == 429: _dead.add("openverse"); return None
        r.raise_for_status()
        out = []
        for x in r.json()["results"]:
            if (x.get("width") or 0) < MIN_W: continue
            lic = f"CC {x['license'].upper()} {x.get('license_version') or ''}".strip() if x["license"] not in ("cc0", "pdm") else x["license"].upper()
            out.append({"src": "openverse", "kind": "image", "id": x["id"], "url": x["url"], "w": x["width"], "h": x["height"],
                        "title": x.get("title") or "", "author": x.get("creator") or "unknown", "license": lic,
                        "license_url": x.get("license_url"), "page": x.get("foreign_landing_url") or x["url"]})
        return out
    return _cached("openverse", q, go) if "openverse" not in _dead else []

_WIKI = {"titles": [], "pool": None}

def wikiart(q):
    """Tadqiqot maqolalarining o'z rasmlari (Commons litsenziyali, mavzuga aniq tegishli). CirrusSearch ishlatmaydi."""
    if _WIKI["pool"] is None:
        pool = []
        for t in _WIKI["titles"]:
            def go(t=t):
                r = _get("commons", "https://en.wikipedia.org/w/api.php",
                         {"action": "query", "titles": t, "generator": "images", "gimlimit": 200, "prop": "imageinfo",
                          "iiprop": "url|size|mime|extmetadata", "iiurlwidth": 1920, "format": "json"}, gap=1.0)
                r.raise_for_status()
                out = []
                for p in (r.json().get("query", {}).get("pages") or {}).values():
                    ii = (p.get("imageinfo") or [{}])[0]
                    if ii.get("mime") not in ("image/jpeg", "image/png") or (ii.get("width") or 0) < 800: continue  # arxiv suratlari kichikroq
                    md = ii.get("extmetadata", {})
                    art = re.sub(r"<[^>]+>", "", html.unescape((md.get("Artist") or {}).get("value", "unknown"))).strip()[:120]
                    desc = re.sub(r"<[^>]+>", "", html.unescape((md.get("ImageDescription") or {}).get("value", "")))[:200]
                    out.append({"src": "wikipedia", "kind": "image", "id": p["title"], "url": ii.get("thumburl") or ii["url"],
                                "w": ii["width"], "h": ii["height"], "title": f"{p['title']} {desc}", "author": art or "unknown",
                                "license": (md.get("LicenseShortName") or {}).get("value", ""),
                                "license_url": (md.get("LicenseUrl") or {}).get("value"), "page": ii.get("descriptionurl")})
                return out
            pool += _cached("wikiart", t, go)
        _WIKI["pool"] = [c for c in pool if license_ok(c["license"])]
    return _WIKI["pool"]


def commons(q):
    def go():
        for i in range(4):  # cirrussearch-too-busy: ko'payib boruvchi kutish bilan qayta urinamiz; baribir bo'lmasa keshlamaymiz
            r = _get("commons", "https://commons.wikimedia.org/w/api.php",
                     {"action": "query", "generator": "search", "gsrnamespace": 6, "gsrsearch": f"{q} filetype:bitmap", "gsrlimit": 15,
                      "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata", "iiurlwidth": 1920, "format": "json"}, gap=2.0)
            r.raise_for_status()
            if "error" not in r.json(): break
            time.sleep(5 * 2 ** i)
        else:
            return None
        out = []
        for p in (r.json().get("query", {}).get("pages") or {}).values():
            ii = (p.get("imageinfo") or [{}])[0]
            if ii.get("mime") not in ("image/jpeg", "image/png") or (ii.get("width") or 0) < MIN_W: continue
            md = ii.get("extmetadata", {})
            lic = (md.get("LicenseShortName") or {}).get("value", "")
            art = re.sub(r"<[^>]+>", "", html.unescape((md.get("Artist") or {}).get("value", "unknown"))).strip()[:120]
            out.append({"src": "commons", "kind": "image", "id": p["title"], "url": ii.get("thumburl") or ii["url"],
                        "w": ii["width"], "h": ii["height"], "title": p["title"], "author": art or "unknown", "license": lic,
                        "license_url": (md.get("LicenseUrl") or {}).get("value"), "page": ii.get("descriptionurl")})
        return out
    return [c for c in _cached("commons", q, go) if license_ok(c["license"])]

QORQINCHLI = re.compile(r"halloween|horror|haunt|pumpkin|scary|spooky|creepy|ghost|witch|skull|zombie|christmas|anime|cartoon", re.I)  # uyqu videosida bo'lmasin

def pixabay(q):
    key = env("PIXABAY_API_KEY")
    if not key: return []
    def go():
        r = _get("pixabay", "https://pixabay.com/api/videos/", {"key": key, "q": q, "per_page": 24 if AMBIENT else 8, "safesearch": "true"})
        if r.status_code == 429: _dead.add("pixabay"); return None
        r.raise_for_status()
        out = []
        for h in r.json().get("hits", []):
            if AMBIENT and QORQINCHLI.search(h.get("tags") or ""): continue
            v = next((x for x in (h["videos"].get(k) for k in ("medium", "large")) if x and x.get("url") and x["width"] >= MIN_W), None)
            if not v: continue  # medium=1080p (~3 MB), large=4K (10-27 MB) faqat medium yo'q bo'lsa
            out.append({"src": "pixabay", "kind": "video", "id": f"pix{h['id']}", "url": v["url"], "w": v["width"], "h": v["height"],
                        "title": (h.get("tags") or "")[:80], "author": h.get("user", "unknown"), "license": "Pixabay License",
                        "license_url": "https://pixabay.com/service/license-summary/", "page": h["pageURL"], "dur": h.get("duration")})
        return out
    return _cached("pixabay24t" if AMBIENT else "pixabay", q, go) if "pixabay" not in _dead else []

def nasa(q):
    if not SPACE.search(q): return []   # kosmik bo'lmagan mavzuga NASA rasmi mos kelmaydi
    def go():
        r = _get("nasa", "https://images-api.nasa.gov/search", {"q": q, "media_type": "image", "page_size": 8})
        r.raise_for_status()
        out = []
        for it in r.json()["collection"]["items"]:
            d = it["data"][0]
            m = _get("nasa", f"https://images-api.nasa.gov/asset/{d['nasa_id']}")
            if m.status_code != 200: continue
            urls = [i["href"] for i in m.json()["collection"]["items"] if re.search(r"~(large|medium|orig)\.jpe?g$", i["href"], re.I)]
            urls.sort(key=lambda u: 0 if "~large" in u else 1 if "~medium" in u else 2)
            if not urls: continue
            out.append({"src": "nasa", "kind": "image", "id": d["nasa_id"], "url": urls[0].replace(" ", "%20"), "w": MIN_W, "h": 720,
                        "title": d.get("title", ""), "author": d.get("photographer") or d.get("center") or "NASA", "license": "NASA (public domain)",
                        "license_url": "https://www.nasa.gov/nasa-brand-center/images-and-media/", "page": f"https://images.nasa.gov/details/{d['nasa_id']}"})
            if len(out) >= 4: break
        return out
    return _cached("nasa", q, go)

def youtube_cc(q):
    """YouTube Data API: faqat Creative Commons (CC BY) videolar; kanal tokeni bilan o'qiydi."""
    tok = os.environ.get("EE_YT_TOKEN")
    if not tok: return []
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    def go():
        c = Credentials.from_authorized_user_file(tok, ["https://www.googleapis.com/auth/youtube"])
        if not c.valid: c.refresh(Request())
        yt = build("youtube", "v3", credentials=c)
        r = yt.search().list(q=q, part="snippet", type="video", videoLicense="creativeCommon", videoDuration="medium", maxResults=5).execute()
        return [{"src": "youtube", "kind": "ytvideo", "id": i["id"]["videoId"], "url": f"https://www.youtube.com/watch?v={i['id']['videoId']}",
                 "w": 1920, "h": 1080, "title": i["snippet"]["title"], "author": i["snippet"]["channelTitle"], "license": "CC BY (YouTube Creative Commons)",
                 "license_url": "https://creativecommons.org/licenses/by/3.0/", "page": f"https://www.youtube.com/watch?v={i['id']['videoId']}"}
                for i in r.get("items", [])]
    return _cached("youtube", q, go)

# --- yuklash ---
def download(c, dst_noext):
    if c["kind"] == "ytvideo":
        dst = dst_noext + ".mp4"
        heavy(["/opt/homebrew/bin/yt-dlp", "-q", "--no-playlist", "--download-sections", "*10-30",
               "-f", "bv*[height<=1080][ext=mp4]/b[height<=1080]", "-o", dst, c["url"]], timeout=900)
        return dst if os.path.exists(dst) else None
    ext = ".mp4" if c["kind"] == "video" else ".jpg"
    dst = dst_noext + ext
    try:
        r = requests.get(c["url"], headers=H, timeout=60, stream=True)
        if r.status_code != 200: return None
        with open(dst, "wb") as f:
            for ch in r.iter_content(1 << 16): f.write(ch)
    except requests.RequestException as e:  # uzilgan yuklash butun run'ni yiqitmasin — keyingi nomzod olinadi
        print(f"  [media] yuklanmadi {c['url'][:60]}: {type(e).__name__}", flush=True)
        if os.path.exists(dst): os.remove(dst)
        return None
    if c["kind"] == "image":
        try:
            with Image.open(dst) as im:
                if im.width < MIN_W: os.remove(dst); return None
        except Exception:
            os.remove(dst); return None
    return dst

def need_count(narration):
    secs = len(narration.split()) / 2.3
    return 1 if secs < 14 else 2 if secs < 24 else 3

def fill_cards(res):
    """Uyqu videosi: klip yetmagan sahnaga matnli kartochka emas, eng uzoq vaqt ko'rinmagan klip qo'yiladi (joyida o'zgartiradi)."""
    pool = {a["id"]: a for v in res.values() for a in v if a["kind"] != "card"}
    if not pool: raise RuntimeError("uyqu videosi uchun bitta ham klip topilmadi")  # butun video kartochkadan iborat bo'lib chiqmasin
    last = {k: -1 for k in pool}; keys = sorted(res, key=int); n = 0
    nxt = {}  # klipning keyingi asl o'rni: yonma-yon takror chiqmasin
    for k in keys:
        for a in res[k]:
            if a["kind"] != "card": nxt[a["id"]] = int(k)
    for i, k in enumerate(keys):
        if res[k][0]["kind"] == "card":
            free = [x for x in pool if abs(nxt.get(x, -99) - int(k)) > 2 and (last[x] < 0 or i - last[x] > 2)] or list(pool)
            res[k] = [pool[min(free, key=lambda x: last[x])]]; n += 1
        for a in res[k]: last[a["id"]] = i
    return n

def find(scenes, mediadir, topic_hint=""):
    """scenes: [(idx, scene)] -> {idx: [asset,...]}; asset: {file, kind, ...credit maydonlari}. Hech narsa topilmasa kind='card'."""
    os.makedirs(mediadir, exist_ok=True)
    mp = os.path.join(mediadir, "assets.json")
    res = json.load(open(mp)) if os.path.exists(mp) else {}
    if AMBIENT: res = {k: v for k, v in res.items() if v[0]["kind"] != "card"}  # kartochkalar qayta qidiriladi
    used, yt_used = set(), 0
    for v in res.values():
        for a in v: used.add(a.get("id")); yt_used += a.get("src") == "youtube"
    lock = threading.Lock()
    rp = os.path.join(os.path.dirname(mediadir), "research.json")
    if os.path.exists(rp) and not _WIKI["titles"]:
        _WIKI["titles"] = [a["url"].rsplit("/wiki/", 1)[-1] for a in json.load(open(rp)).get("articles", []) if "/wiki/" in a.get("url", "")]

    def one(idx, sc):
        nonlocal yt_used
        need, got = need_count(sc["narration"]), []
        qs = list(sc["visual_query"]) + ([topic_hint] if topic_hint else [])
        fns = (wikiart, openverse, commons, pixabay, nasa, youtube_cc)
        if AMBIENT:  # uyqu kanallari: aniq kadr shart emas — sekin tabiat/kosmos videolari, sahna so'rovi + doimiy fon so'rovlari
            need, qs, fns = 1, [AMBIENT[idx % len(AMBIENT)], AMBIENT[(idx + 3) % len(AMBIENT)]], (pixabay, nasa)
        for fn in fns:
            for q in qs:
                if len(got) >= need: break
                if fn is youtube_cc and yt_used >= YT_CAP: break
                try: cands = fn(q)
                except Exception as e: print(f"  [media] {fn.__name__} '{q}': {str(e)[:80]}"); continue
                toks = {w for w in re.findall(r"[a-z0-9]+", q.lower()) if len(w) > 3}
                ov = lambda c: len(toks & set(re.findall(r"[a-z0-9]+", c["title"].lower())))
                # 2026-12-23: mosligi 0 bo'lgan (masalan "light bulb" so'roviga babuin) va vertikal kadrlar tashlanadi
                cands = sorted((c for c in cands if ov(c) > 0 and (c.get("w") or 1) >= (c.get("h") or 0)), key=lambda c: -ov(c))
                for c in cands:
                    with lock:  # bir rasm ikki sahnaga tushmasin
                        if c["id"] in used or len(got) >= need or (c["src"] == "youtube" and yt_used >= YT_CAP): continue
                        used.add(c["id"]); yt_used += c["src"] == "youtube"
                    f = download(c, os.path.join(mediadir, f"s{idx:03d}_{len(got)}"))
                    if not f:
                        with lock: used.discard(c["id"]); yt_used -= c["src"] == "youtube"
                        continue
                    got.append({**c, "file": f})
            if len(got) >= need: break
            # video manbalarni faqat rasm yetmaganda ishlatamiz (yuqoridagi tartib shuni ta'minlaydi)
        if not got: got = [{"kind": "card", "src": "card", "id": f"card{idx}", "file": None}]
        with lock:
            res[str(idx)] = got
            json.dump(res, open(mp, "w"), indent=1)
        print(f"  [media] sahna {idx}: " + ",".join(a["src"] for a in got), flush=True)

    todo = [(i, sc) for i, sc in scenes if str(i) not in res]
    with ThreadPoolExecutor(int(os.environ.get("EE_MEDIA_PAR", "4"))) as ex:  # tarmoq ishi; 4 dan ko'p — manbalar 429 beradi
        list(ex.map(lambda a: one(*a), todo))
    if AMBIENT:
        n = fill_cards(res); json.dump(res, open(mp, "w"), indent=1)
        print(f"  [media] {len({a['id'] for v in res.values() for a in v})} xil klip, {n} sahnada takror", flush=True)
    return {int(k): v for k, v in res.items()}

def credits(res, research_path, out):
    R = json.load(open(research_path))
    assets = []
    for idx, lst in sorted(res.items()):
        for a in lst:
            if a["kind"] == "card": continue
            assets.append({"scene": idx, "source": a["src"], "title": a["title"], "author": a["author"], "license": a["license"],
                           "license_url": a.get("license_url"), "url": a["page"]})
    json.dump({"assets": assets, "text_sources": [{"title": x["title"], "url": x["url"], "license": "CC BY-SA 4.0 (Wikipedia)"} for x in R["articles"]]},
              open(out, "w"), indent=1, ensure_ascii=False)
    return assets

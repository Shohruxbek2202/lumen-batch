# YouTube yuklash : sukut bo'yicha PRIVATE, publishAt faqat aniq berilsa; SRT captions + muqova. Faqat run.py --upload bilan chaqiriladi.
import os, socket, time

def build_description(sc, chapters, credits_path, budget=4800):
    import json
    cr = json.load(open(credits_path))
    def tc(t): t = int(t); return f"{t//3600}:{t%3600//60:02d}:{t%60:02d}" if t >= 3600 else f"{t//60}:{t%60:02d}"
    # YouTube qoidasi: 0:00 dan boshlanadi, har bo'lim >=10 s, kamida 3 ta — aks holda bo'limlar ko'rsatilmaydi
    kept = []
    for t, n in chapters:
        if not kept: kept.append((0, n))
        elif t - kept[-1][0] >= 10: kept.append((t, n))
    ch = "Chapters:\n" + "\n".join(f"{tc(t)} {n}" for t, n in kept) + "\n\n" if len(kept) >= 3 else ""
    head = sc["summary"].strip() + "\n\n" + ch
    seen, full, short = set(), [], []
    for a in cr["assets"]:
        k = (a["title"], a["author"])
        if k in seen: continue
        seen.add(k)
        full.append(f"- {a['title'][:70]} by {a['author'][:50]} ({a['license']}) {a['url']}")
        short.append(f"- {a['title'][:40]} / {a['author'][:30]} ({a['license']})")
    txt = ["- " + f"{s['title']} ({s['license']}) {s['url']}" for s in cr["text_sources"]]
    for lines in (full, short):
        body = "Sources & credits:\nFacts: Wikipedia.\n" + "\n".join(txt) + "\nImages & footage:\n" + "\n".join(lines)
        if len(head + body) <= budget: return head + body
    return (head + body)[:budget]   # TODO: ortiqcha kreditlar birinchi izohga

def service(token):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    creds = Credentials.from_authorized_user_file(token, ["https://www.googleapis.com/auth/youtube"])
    if not creds.valid:
        creds.refresh(Request()); open(token, "w").write(creds.to_json())
    return build("youtube", "v3", credentials=creds)

def put(yt, video, title, description, tags, lang, category, privacy="private", publish_at=None):
    from googleapiclient.http import MediaFileUpload
    from google.auth.exceptions import TransportError
    from httplib2 import HttpLib2Error
    body = {"snippet": {"title": title[:100], "description": description[:4900], "tags": tags[:30], "categoryId": category,
                        "defaultLanguage": lang, "defaultAudioLanguage": lang},
            "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False}}
    if publish_at: body["status"].update(privacyStatus="private", publishAt=publish_at)
    socket.setdefaulttimeout(300)
    req = yt.videos().insert(part="snippet,status", body=body, media_body=MediaFileUpload(video, chunksize=8 * 1024 * 1024, resumable=True, mimetype="video/mp4"))
    resp, errors = None, 0
    while resp is None:
        try: _, resp = req.next_chunk(num_retries=5); errors = 0  # faqat ketma-ket uzilish sanaladi
        except (OSError, HttpLib2Error, TransportError) as e:  # DNS uzilishi ham shu yerda: davom etadi, chala video qolmaydi
            errors += 1
            if errors > 12: raise
            print(f"  upload interrupted ({e!r}), resuming in {15 * errors}s"); time.sleep(min(120, 15 * errors))
    return resp["id"]

def extras(yt, vid, thumb, srt, lang):
    from googleapiclient.http import MediaFileUpload
    try: yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(thumb)).execute()
    except Exception as e: print(f"  thumbnail skipped: {str(e)[:120]}")   # telefon tasdiqlanmagan kanal
    try:
        yt.captions().insert(part="snippet", body={"snippet": {"videoId": vid, "language": lang, "name": "Subtitles", "isDraft": False}},
                             media_body=MediaFileUpload(srt, mimetype="application/octet-stream")).execute()
    except Exception as e: print(f"  captions skipped: {str(e)[:120]}")

def check_long(ch, minutes):
    """Telefon bilan tasdiqlanmagan kanalda >15 daqiqalik video yuklangach o'chiriladi: renderdan OLDIN to'xtaymiz."""
    if minutes < 15: return
    st = service(ch["token"]).channels().list(part="status", mine=True).execute()["items"][0]["status"].get("longUploadsStatus")
    if st != "allowed": raise SystemExit(f"TO'XTADI: kanal uzun video yuklay olmaydi ({st}). youtube.com/verify da telefonni tasdiqlang.")

def bosh_kun(yt, publish_at):
    """Shu kunga (UTC) boshqa video rejalangan bo'lsa, keyingi bo'sh kunga suradi: bitta kunda ikkita uzun video chiqmasin."""
    import datetime as dt
    up = yt.channels().list(part="contentDetails", mine=True).execute()["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
    ids = [x["contentDetails"]["videoId"] for x in yt.playlistItems().list(part="contentDetails", playlistId=up, maxResults=50).execute().get("items", [])]
    band = {v["status"]["publishAt"][:10] for v in (yt.videos().list(part="status,processingDetails", id=",".join(ids)).execute()["items"] if ids else []) if v["status"].get("publishAt") and v["status"].get("uploadStatus") in ("processed", "uploaded")}
    t = dt.datetime.strptime(publish_at, "%Y-%m-%dT%H:%M:%SZ")
    while t.strftime("%Y-%m-%d") in band: t += dt.timedelta(days=1)
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")

def run(ch, folder, sc, final, thumb, srt, desc, privacy="private", publish_at=None):
    yt = service(ch["token"])
    if publish_at:
        t = bosh_kun(yt, publish_at)
        if t != publish_at: print(f"  {publish_at[:10]} band, {t[:10]} ga qo'yildi", flush=True); publish_at = t
    vid = put(yt, final, sc["title"], desc, sc["tags"] + ch.get("hashtags", []), ch["lang"], ch["yt_category"], privacy, publish_at)
    extras(yt, vid, thumb, srt, ch["lang"])
    return vid

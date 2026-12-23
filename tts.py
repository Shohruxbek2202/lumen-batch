# Edge TTS: har sahna matnini mp3 + so'z vaqtlari (json) qilib yozadi (qayta urinish bilan); mavjud fayl o'tkazib yuboriladi
import asyncio, json, os, edge_tts

async def _one(text, out, voice, rate):
    c = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
    words = []
    with open(out + ".mp3", "wb") as f:
        async for ch in c.stream():
            if ch["type"] == "audio": f.write(ch["data"])
            elif ch["type"] == "WordBoundary":
                words.append({"w": ch["text"], "t": round(ch["offset"] / 1e7, 3), "d": round(ch["duration"] / 1e7, 3)})
    assert words, "so'z vaqtlari kelmadi"
    json.dump(words, open(out + ".json", "w"))

async def _all(items, outdir, voice, rate, par=int(os.environ.get("EE_TTS_PAR", "3"))):
    sem = asyncio.Semaphore(par)  # tarmoq ishi: 3 parallel ~3x tez, CPU/RAM deyarli sarflanmaydi

    async def job(k, text):
        out = f"{outdir}/{k}"
        if os.path.exists(out + ".json"): return
        async with sem:
            for i in range(8):  # Edge TTS ba'zan bo'sh javob qaytaradi
                try:
                    await _one(text, out, voice, rate); await asyncio.sleep(1.0); return
                except Exception as e:
                    print(f"  [tts] {k} urinish {i+1}: {type(e).__name__} {str(e)[:80]}", flush=True)
                    await asyncio.sleep(6 * (i + 1))
        raise RuntimeError(f"TTS ishlamadi: {k}")

    await asyncio.gather(*(job(k, t) for k, t in items))

def run(items, outdir, voice, rate="-4%"):
    """items: [(kalit, matn)]"""
    os.makedirs(outdir, exist_ok=True)
    asyncio.run(_all(items, outdir, voice, rate))

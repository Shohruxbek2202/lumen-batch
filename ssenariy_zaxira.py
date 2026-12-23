# Har GitHub kanali uchun keyingi N mavzuning ssenariysini Mac'da (Claude obunasi) oldindan yozib repoga qo'yadi: bulutda LLM limiti xalal bermaydi. python ssenariy_zaxira.py [p1 c1] [--soni 2]
import json, os, subprocess, sys
import common, topics, research, script

def navbat(ch, n):
    """next_topic tartibida: muqovasi borlar oldin."""
    cov = os.path.join(common.ROOT, "covers", ch["name"]); fr = [t["title"] for t in topics.load(ch) if not t["used"]]
    bor = lambda t: any(os.path.exists(os.path.join(cov, f"{common.slugify(t)}.{e}")) for e in ("jpg", "png", "webp"))
    return sorted(fr, key=lambda t: not bor(t))[:n]

def git(*a): subprocess.run(["git", *a], cwd=common.ROOT, check=True)

if __name__ == "__main__":
    n = int(sys.argv[sys.argv.index("--soni") + 1]) if "--soni" in sys.argv else 2
    os.environ["CHATGPT"] = "0"; git("pull", "-q", "--rebase", "--autostash", "origin", "main"); xato = 0
    for nom in [a for a in sys.argv[1:] if a in ("p1", "c1")] or ["p1", "c1"]:
        ch = common.channel(nom)
        for t in navbat(ch, n):
            wd = os.path.join(common.ROOT, "work", nom, common.slugify(t)); os.makedirs(wd, exist_ok=True); R, S = os.path.join(wd, "research.json"), os.path.join(wd, "script.json")
            try:
                if not os.path.exists(R): research.run(t, ch["wiki_lang"], R, maxchars=14000)
                sc = json.load(open(S)) if os.path.exists(S) else script.build(t, ch, ch["minutes"], R, S)
                print(f"OK {nom}: {t} ({sum(len(x['narration'].split()) for _, _, x in script.flat(sc))} so'z)", flush=True)
            except Exception as e: xato += 1; print(f"XATO {nom}: {t}: {str(e)[:150]}", flush=True); continue
            git("add", "-f", R, S)
    if subprocess.run(["git", "diff", "--staged", "--quiet"], cwd=common.ROOT).returncode:
        git("commit", "-qm", "scripts prepared"); git("pull", "-q", "--rebase", "--autostash", "origin", "main"); git("push", "-q")
    sys.exit(bool(xato))

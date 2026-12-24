# GitHub jadvali (cron) bugun ishga tushmagan bo'lsa, kunlik videoni Mac'dan ishga tushiradi. python gh_turtki.py [p1] [--sinov]
import datetime as dt, json, subprocess, sys
REPO, WF = "Shohruxbek2202/lumen-batch", "daily.yml"

def kerakmi(runs, bugun, ch):
    """Bugun (mahalliy sana) ketayotgan yoki tayyor run bo'lsa turtilmaydi: bitta kunda ikkita video chiqmasin. Yiqilgani qayta uriniladi, kuniga ko'pi bilan 3 run."""
    B = [r for r in runs if ch in r["displayTitle"].split() and dt.datetime.fromisoformat(r["createdAt"].replace("Z", "+00:00")).astimezone().date() == bugun]
    return len(B) < 3 and all(r.get("conclusion") == "failure" for r in B)

if __name__ == "__main__":
    ch = next((a for a in sys.argv[1:] if not a.startswith("-")), "p1")
    runs = json.loads(subprocess.run(["gh", "run", "list", "-R", REPO, "-w", WF, "-L", "20", "--json", "createdAt,displayTitle,conclusion"], capture_output=True, text=True, check=True, timeout=60).stdout)
    if not kerakmi(runs, dt.date.today(), ch): print("OK bugungi run bor"); sys.exit()
    if "--sinov" in sys.argv: print("turtish kerak edi (sinov)"); sys.exit()
    subprocess.run(["gh", "workflow", "run", WF, "-R", REPO, "-f", f"channel={ch}", "-f", "publish=yes"], check=True, timeout=60); print("OK turtildi")

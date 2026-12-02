#!/usr/bin/env python3
"""Applyr local server: serves the app and merges three sources into /api/state.
tracker = your applications markdown, bot = the apply bot's panel API, gmail = the bot's status.json.
Paths live in applyr.local.json (gitignored), so no personal data or paths ship in the repo."""
import json, re, hashlib, datetime as dt, pathlib, urllib.request, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).parent
CFG = json.loads((ROOT / "applyr.local.json").read_text())
PAL = ["#2f6fed","#635bff","#e5484d","#12a594","#f76b15","#8e4ec6","#0090ff","#d6409f","#46a758","#ffb224","#5b5bd6","#00a2c7"]
SRC = [("linkedin","LinkedIn"),("greenhouse","Greenhouse"),("lever","Lever"),("ashby","Ashby"),("workday","Workday"),("smartrecruiters","SmartRecruiters"),("icims","iCIMS")]
norm = lambda t: re.sub(r"[^a-z0-9]", "", t.lower())
color = lambda co: PAL[int(hashlib.md5(co.encode()).hexdigest(), 16) % len(PAL)]

def src(url):
    host = url.split("/")[2] if url.count("/") >= 2 else ""
    return next((n for k, n in SRC if k in host), host.replace("www.", "").split(".")[0].title() or "Direct")

def tracker(md):
    out = []
    for blk in re.split(r"\n## ", md)[1:]:
        head, _, body = blk.partition("\n")
        f = lambda k: (re.search(rf"\*\*{k}:\*\*\s*(.+)", body) or [None, ""])[1].strip()
        date = re.search(r"\d{4}-\d{2}-\d{2}", f("Applied"))
        if not date: continue
        co, role = (re.split(r"\s+[—–-]\s+|, ", head.strip(), maxsplit=1) + [""])[:2]
        raw = f("Status").lower()
        st = "rej" if re.search(r"reject|lapsed|ended|expired|closed", raw) else "oa" if re.search(r"\boa\b|assessment|team matching|interview|codesignal|hackerrank", raw) else "sent"
        url = (re.search(r"https?://[^\s)]+", f("Posting")) or [""])[0]
        out.append(dict(co=co, role=role or "Intern", at=date[0] + "T12:00", src=src(url), st=st, loc=f("Location") or "Not listed",
                        url=url or "#", ans=[], jd=f("Notes") or "No notes saved.", ev=[]))
    return out

def bot():
    try: return json.load(urllib.request.urlopen(CFG["bot"] + "/api", timeout=3))
    except Exception: return None

def state():
    apps = tracker(pathlib.Path(CFG["tracker"]).read_text())
    b = bot() or {}
    gmail = b.get("status") or {}
    for a in apps:  # gmail verdicts beat the tracker's text
        g = next((v for v in gmail.values() if norm(v.get("co", "")) == norm(a["co"])), None)
        if g:
            a["st"] = {"oa": "oa", "rejected": "rej"}.get(g.get("status"), a["st"])
            a["ev"] = [[g.get("date", "") + "T09:00", g.get("subject", "Email from " + a["co"])]]
    for j in b.get("jobs", []):  # filled jobs handed to you: top companies, logins, captchas, unanswered questions
        if j["status"] != "ready": continue
        n = len(j.get("unans") or [])
        wait = "Filled and ready. Top company, so you press submit." if j.get("big") or j.get("priority") else f"{n} question{'s' * (n != 1)} need you" if n else "Handed to you: login, captcha or Workday"
        apps.append(dict(co=j["co"] or "Unknown", role=j["role"] or "Intern", at=(dt.datetime.fromtimestamp(j["t"]) if j.get("t") else dt.datetime.now()).strftime("%Y-%m-%dT%H:%M"),
                         src=src(j["url"]), st="you", loc=j.get("loc") or "Not listed", url=j["url"], ans=[[q, "No saved answer yet"] for q in (j.get("unans") or [])],
                         jd=(j.get("jd") or "")[:4000], wait=wait, bot_id=j["id"]))
    for i, a in enumerate(apps, 1): a["id"], a["c"] = i, color(a["co"])
    today = dt.date.today(); per = {}
    for a in apps:
        if a["st"] != "you": per[a["at"][:10]] = per.get(a["at"][:10], 0) + 1
    q = [j for j in b.get("jobs", []) if j["status"] == "queued"]
    return dict(apps=apps, profile=CFG.get("profile"), resume=CFG.get("resume"), gmail=bool(gmail), today=str(today), today_i=today.weekday(), running=bool(b.get("running")), queued=len(q),
                queue=[[j["co"], color(j["co"]), j["role"], src(j["url"])] for j in q[:4]],
                past=[[(today - dt.timedelta(d)).weekday(), per.get(str(today - dt.timedelta(d)), 0)] for d in range(6, 0, -1)])

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, body, ct):
        b = body.encode(); self.send_response(200); self.send_header("Content-Type", ct); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path == "/api/state": return self.send(json.dumps(state(), ensure_ascii=False), "application/json")
        self.send((ROOT / "index.html").read_text(), "text/html; charset=utf-8")
    def do_POST(self):  # start / pause / show, passed straight to the bot
        if not self.path.startswith("/api/cmd?"): self.send_response(404); self.end_headers(); return
        try: urllib.request.urlopen(urllib.request.Request(CFG["bot"] + "/?" + self.path.split("?", 1)[1], method="POST"), timeout=3); self.send("ok", "text/plain")
        except Exception as e: self.send_response(502); self.end_headers()

if __name__ == "__main__":
    if "--check" in sys.argv:  # smallest self check: the merge runs and finds applications
        s = state(); assert s["apps"] and len(s["past"]) == 6, "no applications found"; print(len(s["apps"]), "apps,", sum(a["st"] == "you" for a in s["apps"]), "need you, running", s["running"]); sys.exit()
    ThreadingHTTPServer(("127.0.0.1", CFG.get("port", 8790)), H).serve_forever()

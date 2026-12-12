#!/usr/bin/env python3
"""Applyr local server: serves the app and merges three sources into /api/state.
tracker = your applications markdown, bot = the apply bot's panel API, gmail = the bot's status.json.
Paths live in applyr.local.json (gitignored), so no personal data or paths ship in the repo."""
import json, os, re, hashlib, datetime as dt, pathlib, urllib.request, urllib.parse, sys, shutil, subprocess, threading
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
        st = ("rej" if re.search(r"reject|lapsed|ended|expired|closed", raw)  # order matters: "oa passed, then rejected" is rejected
              else "int" if re.search(r"team matching|interview|advanced|completed|passed", raw)
              else "oa" if re.search(r"\boa\b|assessment|codesignal|hackerrank", raw) else "sent")
        url = (re.search(r"https?://[^\s)]+", f("Posting")) or [""])[0]
        out.append(dict(co=co, role=role or "Intern", at=date[0] + "T12:00", src=src(url), via=f("Applied via"), st=st, loc=f("Location") or "Not listed",
                        url=url or "#", ans=[], jd=f("Notes") or "No notes saved.", ev=[], head=norm(head)))
    return out

_hub = {}
def hub():
    """applications from the internship hub page (a JS array literal): full JD, summary and the exact resume sent. cached by mtime."""
    f = P("hub")
    if not f or not f.exists(): return []
    m = f.stat().st_mtime
    if _hub.get("m") != m:
        t = f.read_text(); i = t.index("[", t.index("const APPLICATIONS")); j, depth, q = i, 0, None
        while True:  # find the matching ] while skipping strings and template literals
            ch = t[j]
            if q:
                if ch == "\\": j += 1
                elif ch == q: q = None
            elif ch in "\"'`": q = ch
            elif ch == "[": depth += 1
            elif ch == "]":
                depth -= 1
                if not depth: break
            j += 1
        out = subprocess.run(["node", "-e", "let s='';process.stdin.on('data',d=>s+=d).on('end',()=>process.stdout.write(JSON.stringify(eval(s))))"], input=t[i:j + 1], capture_output=True, text=True)
        _hub.update(m=m, v=json.loads(out.stdout) if out.returncode == 0 else [])
    return _hub["v"]

def bot():
    try: return json.load(urllib.request.urlopen(CFG["bot"] + "/api", timeout=3))
    except Exception: return None

P = lambda k: pathlib.Path(CFG[k]) if CFG.get(k) else None

def _read(p, timeout=3):
    """p.read_text() off the calling thread: a slow network/Drive-synced mount must not freeze state() for everyone."""
    out = []
    t = threading.Thread(target=lambda: out.append(p.read_text()), daemon=True)
    t.start(); t.join(timeout)
    if t.is_alive():
        print(f"jload timeout: {p}", file=sys.stderr); return None
    return out[0] if out else None

def jload(p, d):
    if not p or not p.exists(): return d
    try:
        text = _read(p)
        return json.loads(text) if text is not None else d
    except Exception:
        return d

def setup(b):
    home = P("bot_home"); sets = jload(home / "settings.json", {}) if home else {}
    rules = jload(P("answers"), [])
    qs = sorted((b.get("questions") or {}).items(), key=lambda kv: kv[1].get("ts", ""), reverse=True)
    today = dt.date.today().isoformat(); res = P("resume_path")
    return dict(answers=[[x["q"], x["a"], x.get("learned", "")] for x in rules],
                questions=[[k, v["q"], v.get("co", ""), v.get("guess", "")] for k, v in qs[:40]], qtotal=len(qs),
                daily=sets.get("daily", b.get("daily", 10)), easy_daily=sets.get("easy_daily", 15), total=sets.get("total", 25), auto=bool(sets.get("auto")), easy_on=sets.get("easy_on", True), unlimited=bool(sets.get("unlimited")), ai_cents=sets.get("ai_cents", 25),
                li_loads=jload(P("li_state"), {}).get("loads", {}).get(today, 0), li_cap=80,
                resume=dict(name=res.name if res else "", ok=bool(res and res.exists()), tailored=len(list((home / "resumes").glob("*.pdf"))) if home else 0),
                gmail=bool(home and (home / "gmail.json").exists()), linkedin=bool(home and (home / "profile").exists()),
                ai=bool(P("ai_cli") and P("ai_cli").exists()), data_dir=str(home or ""), bot=bool(b))

def save(body):
    """merge edits into the files the bot reads. answers merge by original question, so rules the bot learned meanwhile survive."""
    if "profile" in body:
        CFG["profile"] = {**(CFG.get("profile") or {}), **body["profile"]}
        (ROOT / "applyr.local.json").write_text(json.dumps(CFG, indent=1))
    if "answers" in body:
        for q, *_ in body["answers"].get("rows", []): re.compile(q)  # rules are regexes; a bad one would crash the bot
        f = P("answers"); cur = jload(f, []); shutil.copy(f, P("bot_home") / "answers.applyr-backup.json")
        drop = set(body["answers"].get("del", [])); by = {x["q"]: x for x in cur}
        for q, a, o in body["answers"].get("rows", []):
            if o in by: by[o].update(q=q, a=a)
            elif q: cur.append(dict(q=q, a=a, learned=f"{dt.date.today()} applyr"))
        f.write_text(json.dumps([x for x in cur if x["q"] not in drop], indent=1, ensure_ascii=False))
    if any(k in body for k in ("daily", "easy_daily", "total", "auto", "easy_on", "unlimited", "ai_cents")):
        f = P("bot_home") / "settings.json"; cur = jload(f, {})
        cur.update({k: max(0, int(body[k])) for k in ("daily", "easy_daily", "total", "ai_cents") if k in body})  # no ceilings: the user decides
        cur.update({k: bool(body[k]) for k in ("auto", "easy_on", "unlimited") if k in body}); f.write_text(json.dumps(cur, indent=1))
        (P("bot_home") / "done_today").unlink(missing_ok=True)  # a raised cap should start it again today
        cmd("c=restart")  # the bot reads its caps at start

# ---- one Run for both bots: the main bot (Simplify list + Instagram stories) and LinkedIn Easy Apply ----
LI = {"p": None}
def li_alive():
    if LI["p"] and LI["p"].poll() is None: return True
    return subprocess.run(["pgrep", "-f", CFG.get("li_script") or "li_easy.py"], capture_output=True).returncode == 0  # started by hand counts too

def li_start():
    if not CFG.get("li_script") or li_alive() or not jload(P("bot_home") / "settings.json", {}).get("easy_on", True): return
    h = CFG.get("li_hours", [9, 22])
    if not h[0] <= dt.datetime.now().hour < h[1]: return  # the script refuses outside these hours anyway
    try: urllib.request.urlopen("http://localhost:9222/json/version", timeout=2)
    except Exception:  # its signed-in chrome isn't up: start it with the debug port the script attaches to
        subprocess.run(["open", "-na", "Google Chrome", "--args", "--remote-debugging-port=9222", "--user-data-dir=" + CFG["li_chrome"]])
        for _ in range(20):
            try: urllib.request.urlopen("http://localhost:9222/json/version", timeout=1); break
            except Exception: __import__("time").sleep(1)
    LI["p"] = subprocess.Popen([CFG["bot_python"], CFG["li_script"]], cwd=CFG["bot_dir"], stdout=open(CFG["li_log"], "a"), stderr=subprocess.STDOUT)

def li_show(co):
    """bring the linkedin chrome tab for this company to the front (the bot's own chrome, on its debug port)"""
    tabs = [t for t in json.load(urllib.request.urlopen("http://localhost:9222/json/list", timeout=3)) if t["type"] == "page" and "linkedin.com/jobs" in t["url"]]
    key = urllib.parse.quote(co)
    t = next((t for t in tabs if f"companyName={key}" in t["url"] or f"companyName={co}" in t["url"]), tabs[0] if tabs else None)
    if not t: raise RuntimeError("no linkedin tab open")
    urllib.request.urlopen(f"http://localhost:9222/json/activate/{t['id']}", timeout=3)
    pid = subprocess.run(["pgrep", "-o", "-f", "user-data-dir=" + CFG["li_chrome"]], capture_output=True, text=True).stdout.strip()
    if pid:  # activate that chrome instance, not the everyday one
        from AppKit import NSApplication, NSRunningApplication
        app = NSRunningApplication.runningApplicationWithProcessIdentifier_(int(pid))
        me = NSApplication.sharedApplication()
        if hasattr(me, "yieldActivationToApplication_"): me.yieldActivationToApplication_(app)  # macos 14+: the active app (applyr, you just clicked it) has to hand focus over
        app.activateWithOptions_(1 << 1)

def li_stop():
    if LI["p"] and LI["p"].poll() is None: LI["p"].terminate()
    subprocess.run(["pkill", "-f", CFG.get("li_script") or "li_easy.py"])

def run(on):
    cmd("c=start" if on else "c=pause")  # raises if the main bot is down, so the UI can say so
    threading.Thread(target=li_start if on else li_stop, daemon=True).start()  # chrome can take a few seconds

def restart():
    """always gets the backend back: restart through the bot if it answers, else kick its launchd job."""
    li_stop()
    try: cmd("c=restart")
    except Exception:
        if CFG.get("bot_launchd"): subprocess.run(["launchctl", "kickstart", "-k", f"gui/{os.getuid()}/{CFG['bot_launchd']}"])

def cmd(q):
    urllib.request.urlopen(urllib.request.Request(CFG["bot"] + "/?" + q, method="POST"), timeout=3)

STEPS = [  # bot log line -> what a person would call it
    (r"^step ", "Opened the posting"), (r"entry click True", "Clicked apply"), (r"autofill triggered True", "Simplify is autofilling"),
    (r"resume uploaded", "Uploaded your resume"), (r"workday account created", "Made a Workday account"), (r"gaps (re-)?answered (\d+)", None),
    (r"next click True", "Next page"), (r"submit confirmed True", "Submitted"), (r"same page, same gaps", "Stuck, handing it to you"),
    (r"legal question, no rule", "Legal question, saving it for you")]

def tail(path, n=16000):
    if not path or not path.exists(): return []
    with path.open("rb") as f:
        f.seek(max(0, path.stat().st_size - n)); return f.read().decode(errors="ignore").splitlines()

def human(line):
    line = line.strip()
    for pat, say in STEPS:
        m = re.search(pat, line)
        if m: return say or (f"Answered {m.group(2)} question{'s' * (m.group(2) != '1')}" if m.group(2) != "0" else None)
    return None

def now(b):
    """what each bot is doing this second: the job it's filling and its last few steps from the log"""
    out = []
    for j in [x for x in b.get("jobs", []) if x["status"] == "filling"][:1]:
        lines = tail(P("bot_log")); i = max((k for k, l in enumerate(lines) if l.startswith("step ")), default=len(lines))
        steps = [h for h in map(human, lines[i:]) if h]
        out.append(dict(bot="main", id=j["id"], co=j["co"] or "Unknown", role=j["role"], src=src(j["url"]), since=j.get("t") or 0, steps=list(dict.fromkeys(steps))[-3:]))
    if li_alive():
        lines = tail(P("li_log"), 6000); fit = [l for l in lines if "fits:" in l]
        if fit:
            co, role, *_ = (fit[-1].split("fits:", 1)[1].split(" | ") + ["", ""])
            out.append(dict(bot="linkedin", co=co.strip(), role=role.strip(), src="LinkedIn", since=0, steps=["Filling Easy Apply"]))
    return out

def state():
    apps = tracker(pathlib.Path(CFG["tracker"]).read_text())
    by = {a["head"]: a for a in apps}  # "## Company, Role" headings: commas can sit inside either part, so match on the whole heading
    def find(co, role, date=None):
        a = by.get(norm(co + role))
        if a or not co: return a
        hits = [x for x in apps if x.get("head", "").startswith(norm(co)) and (date is None or x["at"][:10] == date)]
        return hits[0] if len(hits) == 1 else None
    for h in hub():  # the hub adds the full JD and the exact resume; the tracker stays the source of truth for status
        d = {x.get("k"): x.get("v") for x in h.get("details", [])}
        a = find(h.get("company", ""), h.get("role", ""), h.get("dateApplied"))
        jd = "\n\n".join(x for x in [h.get("jdSynthesis"), (h.get("jdVerbatim") or "")[:6000]] if x)
        if a:
            a["co"], a["role"] = h.get("company") or a["co"], h.get("role") or a["role"]  # the hub keeps company and role apart
            if jd: a["jd"] = jd
            if h.get("resumeFile"): a["resume"] = h["resumeFile"].split("/")[-1]
        else:
            url = h.get("url") or "#"
            a = dict(co=h.get("company", ""), role=h.get("role", "") or "Intern", at=(h.get("dateApplied") or "2000-01-01") + "T12:00", src=src(url), st="sent",
                     loc=d.get("Location") or "Not listed", url=url, ans=[], jd=jd or "No notes saved.", ev=[], resume=(h.get("resumeFile") or "").split("/")[-1] or None)
            apps.append(a); by[norm(a["co"] + a["role"])] = a
    for v in jload(P("ai_answers"), {}).values():  # answers the AI wrote, attached to the application they went into
        a = find(v.get("co", ""), v.get("role", ""))
        if a and v.get("q"): a["ans"].append([v["q"], v.get("a", ""), 1])
    b = bot() or {}
    gmail = b.get("status") or {}
    for g in gmail.values():
        # the bot tags emails from body keywords, so newsletters and confirmations get tagged too. the email lands on the timeline of
        # the latest application at that company; it only changes status when the subject names an assessment and the tracker has nothing newer.
        d = g.get("date", ""); at = [a for a in apps if norm(a["co"]) == norm(g.get("co", "")) and a["at"][:10] <= (d or "9")]
        if not at: continue
        a = max(at, key=lambda x: x["at"]); subj = " ".join((g.get("subject") or "Email").split())
        a["ev"].append([d + "T09:00", "Email: " + subj])
        if a["st"] == "sent" and re.search(r"(?i)assessment|codesignal|hackerrank|codility|hirevue|karat|coding challenge|online test", subj): a["st"] = "oa"
    opts = [(re.sub(r"[^a-z0-9]", "", v["q"].lower())[:40], v.get("opts") or []) for v in (b.get("questions") or {}).values()]
    pick = lambda u: next((o for k, o in opts if o and k and re.sub(r"[^a-z0-9]", "", u.lower())[:40] == k), [])  # dropdown choices the bot saw for this question
    for j in b.get("jobs", []):  # filled jobs handed to you: top companies, logins, captchas, unanswered questions
        if j["status"] != "ready": continue
        n = len(j.get("unans") or [])
        wait = "Filled and ready. Top company, so you press submit." if j.get("big") or j.get("priority") else f"{n} question{'s' * (n != 1)} need{'s' * (n == 1)} you" if n else "Handed to you: login, captcha or Workday"
        apps.append(dict(co=j["co"] or "Unknown", role=j["role"] or "Intern", at=(dt.datetime.fromtimestamp(j["t"]) if j.get("t") else dt.datetime.now()).strftime("%Y-%m-%dT%H:%M"),
                         src=src(j["url"]), st="you", loc=j.get("loc") or "Not listed", url=j["url"], ans=[[q, "No saved answer yet", 0, pick(q)] for q in (j.get("unans") or [])],
                         jd=(j.get("jd") or "")[:4000], wait=wait, bot_id=j["id"]))
    for i, a in enumerate(apps, 1): a["id"], a["c"] = i, color(a["co"])
    today = dt.date.today(); per = {}
    for a in apps:
        if a["st"] != "you": per[a["at"][:10]] = per.get(a["at"][:10], 0) + 1
    q = [j for j in b.get("jobs", []) if j["status"] == "queued"]
    li = jload(P("li_state"), {})
    return dict(now=now(b), li=dict(running=li_alive(), today=li.get("easy", {}).get(str(today), 0)), setup=setup(b), apps=apps, profile=CFG.get("profile"), resume=CFG.get("resume"), gmail=bool(gmail), today=str(today), today_i=today.weekday(), running=bool(b.get("running")), queued=len(q),
                queue=[[j["co"], color(j["co"]), j["role"], src(j["url"]), j.get("src") == "link"] for j in sorted(q, key=lambda j: (not j.get("story"), not j.get("big")))[:30]],
                past=[[(today - dt.timedelta(d)).weekday(), per.get(str(today - dt.timedelta(d)), 0)] for d in range(6, 0, -1)])

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, body, ct):
        b = body.encode(); self.send_response(200); self.send_header("Content-Type", ct); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path == "/api/state": return self.send(json.dumps(state(), ensure_ascii=False), "application/json")
        if self.path == "/logo.png":
            b = (ROOT / "logo.png").read_bytes(); self.send_response(200); self.send_header("Content-Type", "image/png"); self.send_header("Content-Length", str(len(b))); self.end_headers(); return self.wfile.write(b)
        self.send((ROOT / "index.html").read_text(), "text/html; charset=utf-8")
    def do_POST(self):
        try:
            if self.path in ("/api/run?on=1", "/api/run?on=0"): run(self.path.endswith("1"))
            elif self.path == "/api/restart": restart()
            elif self.path == "/api/teach":
                t = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if not t.get("q") or not str(t.get("a", "")).strip(): raise ValueError("type an answer first")
                cmd("c=teach&a=" + urllib.parse.quote(json.dumps(dict(q=t["q"], a=str(t["a"]).strip())), safe=""))
            elif self.path == "/api/addlink":
                u = json.loads(self.rfile.read(int(self.headers["Content-Length"]))).get("url", "").strip()
                if not re.match(r"https?://\S+$", u): raise ValueError("paste a full job link starting with https://")
                if "linkedin.com" in u: raise ValueError("LinkedIn links go through Easy Apply, not this queue")
                cmd("c=addlink&a=" + urllib.parse.quote(u, safe=""))
            elif self.path.startswith("/api/lishow?co="): li_show(urllib.parse.unquote(self.path.split("=", 1)[1]))
            elif self.path.startswith("/api/cmd?"): cmd(self.path.split("?", 1)[1])  # start, pause, answer: passed straight to the bot
            elif self.path == "/api/save": save(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            elif self.path == "/api/reveal": subprocess.run(["open", "-R", CFG["resume_path"]] if self.headers.get("X-What") == "resume" else ["open", CFG["bot_home"]])
            else: self.send_response(404); self.end_headers(); return
            self.send("ok", "text/plain")
        except Exception as e:
            b = str(e)[:200].encode(); self.send_response(400); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

if __name__ == "__main__":
    if "--check" in sys.argv:
        import tempfile  # answers merge: edit, add, delete, and a rule the bot added meanwhile survives
        t = pathlib.Path(tempfile.mkdtemp()); (t / "a.json").write_text(json.dumps([dict(q="relocate", a="Yes", learned="x"), dict(q="visa", a="No"), dict(q="bot new", a="1")]))
        keep = dict(CFG); CFG.update(answers=str(t / "a.json"), bot_home=str(t))
        save({"answers": {"rows": [["relocat", "Yes!", "relocate"], ["remote", "Yes", None]], "del": ["visa"]}})
        got = json.loads((t / "a.json").read_text()); CFG.clear(); CFG.update(keep)
        assert [x["q"] for x in got] == ["relocat", "bot new", "remote"] and got[0]["a"] == "Yes!" and got[0]["learned"] == "x", got  # smallest self check: the merge runs and finds applications
        s = state(); assert s["apps"] and len(s["past"]) == 6, "no applications found"; print(len(s["apps"]), "apps,", sum(a["st"] == "you" for a in s["apps"]), "need you, running", s["running"]); sys.exit()
    ThreadingHTTPServer(("127.0.0.1", CFG.get("port", 8790)), H).serve_forever()

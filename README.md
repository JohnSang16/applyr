<div align="center">
  <img src="logo.png" width="88" alt="Applyr logo">
  <h1>Applyr</h1>
  <p><b>See every internship you applied to, and only touch the ones that need you.</b></p>
  <p>A desktop dashboard for your auto apply bot. It runs on your computer and nowhere else.</p>
  <p>Want to see it first? Download the repo and open <code>index.html</code>. No install, sample data.</p>

  ![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB)
  ![macOS](https://img.shields.io/badge/platform-macOS-lightgrey)
  ![Local only](https://img.shields.io/badge/data-stays%20on%20your%20computer-7d8eff)
  [![MIT license](https://img.shields.io/badge/license-MIT-green)](LICENSE)
</div>

<br>

![Applyr in 15 seconds: press Start applying and the bot fills internship applications for you](docs/demo.gif)

## Why Applyr

Applying at volume means filling the same form over and over, then losing track of where you applied. Bots do the filling. None of them tell you what happened.

Applyr sits on top of your bot. Open it and see three things: how many went out today, which are stuck on you, and who wrote back.

![The Applyr dashboard: today's goal, what the bot is filling right now, and what needs you](docs/dashboard.png)

![An inbox full of application confirmations from one afternoon of Applyr's bot running](docs/inbox.png)
<sub>One afternoon, one inbox.</sub>

## What you get

- **One list of every application.** Company, role, date, status, the exact resume you sent and every answer on the form.
- **A short "needs you" queue.** Only the jobs the bot could not finish: an account to create, a question it could not answer, an assessment with a due date.
- **Replies from Gmail, sorted for you.** Assessments and rejections show up on the right application without you opening your inbox.
- **You approve the big ones.** Jobs at top companies get filled but never submitted. You read them over and press submit yourself.
- **Answers that get learned.** Answer a stuck question once and every job waiting on it goes back in line.
- **Your limits, your call.** Pick how many to send each day, any number, or turn on No limit. You also set how much of your Claude plan one AI answer can use. The only fixed cap is LinkedIn page loads per day, which protects your account.

<table>
  <tr>
    <td width="50%"><img src="docs/application.png" alt="An application with the resume and every answer that was sent"><br><sub>Every application keeps the resume and answers that were sent.</sub></td>
    <td width="50%"><img src="docs/setup.png" alt="Setup: profile, resume, job targets, daily plan and saved answers"><br><sub>Setup holds what the bot fills in, in one place.</sub></td>
  </tr>
</table>

## Quick start

**1. Try the demo (no install).** Download the repo and open `index.html` in your browser. It runs on sample data, so you can click through everything first.

**2. Install the app** (macOS, Python 3.10 or newer):

```bash
git clone https://github.com/JohnSang16/applyr.git
cd applyr
python3 -m venv .venv && .venv/bin/pip install pywebview
cp applyr.local.example.json applyr.local.json
```

**3. Point it at your data.** Open `applyr.local.json` and set `tracker` to your applications file (format below) and `bot` to your bot's address. Every path stays on your computer; the file is gitignored.

**4. Open it.**

```bash
./applyr
```

Prefer a browser? `python3 server.py` serves the same app at `http://127.0.0.1:8790`.

> [!TIP]
> Applyr works with any bot that answers the two requests described in [Connect your bot](#connect-your-bot). Bring your own and you are set.

## Connect your bot

Your bot needs to answer two requests on its own local port:

| Request | What it does |
| --- | --- |
| `GET /api` | Returns `{"jobs": [...], "running": true}`. Each job has `id`, `co`, `role`, `url` and a `status` of `queued`, `filling`, `ready`, `stuck` or `submitted`. |
| `POST /?start`, `/?pause`, `/?restart` | Starts, pauses or restarts the bot. `/?show&id=` brings that job's tab to the front. |

Jobs marked `ready` or `stuck` land in "needs you". The job marked `filling` shows live on the dashboard.

## FAQ

**Does anything leave my computer?**
No. There is no Applyr server or account. The app reads files on your machine and talks to a bot on `127.0.0.1`.

**How do I keep my sending steady?**
Pick a daily target and Applyr paces to it, with no ceiling, or turn on **No limit** to apply until the queue is empty. **AI spend per question** sets the most of your Claude plan one answer can use, in cents (essays get 3x). It runs on your own Claude login, not a paid API key. LinkedIn page loads per day stay capped so your account doesn't get flagged.

**Who submits to top companies?**
You do. Those get filled and wait for your review, so the best ones go out exactly as you want.

**What platforms does it run on?**
A native window on Mac, and `python3 server.py` serves the same dashboard in any browser.

## How it works

`server.py` merges these sources into one `/api/state` that `index.html` draws:

- **tracker**: a markdown log of submitted applications, the source of truth for status. Each one is a `## Company, Role` block with `Applied`, `Status`, `Location` and `Posting` fields.
- **bot**: your bot's local API. Jobs waiting on you show under "needs you". Start and Pause go to it.
- **gmail**: assessment and rejection verdicts your bot reads from your inbox.
- **hub** (optional): an HTML page with a `const APPLICATIONS = [...]` array, which adds the full job description and the exact resume sent.
- **ai answers** (optional): a JSON log of answers an AI wrote, attached to the application they went into and marked in the app.

Setup reads and writes the files the bot uses. Saved answers merge by question and back up the file first, so rules the bot learns in the meantime survive. Daily caps are saved to `settings.json` and restart the bot.

`app.py` opens `index.html` in a native window with pywebview and runs the server inside it. If macOS kills the window's web process (low memory, waking from sleep) the page reloads on its own.

### Configuration

All settings live in `applyr.local.json`. Start from `applyr.local.example.json`.

| Key | Required | What it is |
| --- | --- | --- |
| `tracker` | yes | Your applications markdown file |
| `bot` | yes | Your bot's local address, like `http://127.0.0.1:8765` |
| `port` | no | Port for the dashboard, default `8790` |
| `profile`, `resume_path` | no | Shown and edited in Setup |
| `answers` | no | Saved answers file the bot reads |
| `hub`, `ai_answers` | no | Extra detail for each application |
| `bot_launchd` | no | launchd label used to restart a bot that stopped answering |
| `li_script`, `li_chrome`, `li_log`, `li_hours` | no | Optional LinkedIn Easy Apply script, its signed in Chrome profile, log, and the hours it may run |

### Check your setup

```bash
python3 server.py --check
```

Runs the data merge and answer saving against your files and prints what it found.

## Contributing

Issues and pull requests are welcome. The whole UI is one file, `index.html`, and the server is one file, `server.py`, with no build step.

## Disclaimer

Applyr is for managing your own job applications. You are responsible for following each site's terms of service. Review what gets sent in your name.

## License

[MIT](LICENSE). Use it, change it, ship it.

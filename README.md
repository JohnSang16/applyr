# Applyr

A local, open source dashboard for auto applying to internships. It shows every application you sent, what is waiting on you, and replies from Gmail, and starts or pauses your apply bot.

Nothing leaves your computer. There is no Applyr server.

## Run

```
cp applyr.local.example.json applyr.local.json   # point it at your tracker, bot and data files
python3 -m venv .venv && .venv/bin/pip install pywebview
./applyr                                          # opens the native window (server runs inside it on :8790)
python3 server.py --check                         # self check: data merge and answer saving
```

`python3 server.py` alone serves the same UI to any browser.

## How it works

`server.py` merges these sources into `/api/state`:

- **tracker**: a markdown log of submitted applications (`## Company, Role` blocks with `Applied`, `Status`, `Location`, `Posting` fields), the source of truth for status
- **hub** (optional): an HTML page with a `const APPLICATIONS = [...]` array, which adds the full job description and the exact resume sent
- **ai answers** (optional): a JSON log of answers the AI wrote, attached to the application they went into
- **bot**: the apply bot's local API (`/api`), whose filled jobs waiting on you show up under Needs you; Run sends `start` and `pause`
- **gmail**: assessment and rejection verdicts the bot reads from your inbox

`index.html` is the whole UI. Opened as a plain file it runs on demo data.

Setup reads and writes what the bot uses: saved answers (edits merge by question and back up the file first, so rules the bot learns meanwhile survive), the questions waiting on you (answering one goes through the bot, which requeues the jobs stuck on it), and the daily caps in `settings.json` (saving restarts the bot). Hard safety limits, like 80 LinkedIn page loads a day, are shown but can't be raised from the app.

Job targets are not wired to the bot yet.

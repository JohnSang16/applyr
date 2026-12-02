# Applyr

A local, open source dashboard for auto applying to internships. It shows every application you sent, what is waiting on you, and replies from Gmail, and starts or pauses your apply bot.

Nothing leaves your computer. There is no Applyr server.

## Run

```
cp applyr.local.example.json applyr.local.json   # point it at your tracker and bot
./applyr                                          # starts the server on :8790 and opens the app window
python3 server.py --check                         # sanity check the data merge
```

Needs Python 3 and Google Chrome. No dependencies.

## How it works

`server.py` merges three sources into `/api/state`:

- **tracker**: a markdown log of submitted applications (`## Company, Role` blocks with `Applied`, `Status`, `Location`, `Posting` fields)
- **bot**: the apply bot's local API (`/api`), whose filled jobs waiting on you show up under Needs you; Run sends `start` and `pause`
- **gmail**: assessment and rejection verdicts the bot reads from your inbox

`index.html` is the whole UI. Opened as a plain file it runs on demo data.

Setup and Settings are still demo screens.

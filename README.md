# Axon

**Watch AI test users try your website, and see where they get stuck.**

Paste a link and one task, such as "book a visit". Up to five AI test users open the site in a real
browser at the same time. You watch their screens live, then get a report: who finished, who left, the exact
step where it went wrong, and problems measured on each page.

Axon also has a **web scout**. Ask it a question and it searches several open indexes, opens the best pages
live, and answers with a checked quote for every line. Or name some columns and it collects a table from a website.

## Why the test users are different

If you ask an AI model to "act like a confused user", it still understands everything. So Axon does not ask it
to act. Code removes what the person could not see or use *before* the model gets the page.

| Test user | What the code enforces |
| --- | --- |
| Lakshmi, first smartphone | Small phone, slow 4G, slow CPU. English longer than 12 words is hidden. |
| Arjun, impatient student | Phone, 7 steps at most, leaves if a page takes over 5 seconds. |
| Joseph, weak eyesight | Text under 14 px is replaced with "too small to read". |
| Meera, keyboard only | Can use only what the Tab key reaches. |
| Ravi, careful shop owner | Laptop. No hard limit, looks for price and contact details before trusting. |

Success is checked on the page: give Axon the words that show the task worked, and a test user who only
*thinks* they finished does not count.

## How it works

```
Browser (Next.js)
   |  POST /api/tests, /api/questions, /api/collections
   |  GET  /api/runs/{id}/events   (live stream, continues after a lost connection)
FastAPI --- Runner (queue, time limit) --- SQLite (each run is a list of events)
   |
   +-- people/   look at the screen -> AI picks one action -> code checks it -> do it -> repeat
   +-- scout/    plan -> search all sources -> merge -> open pages -> best passages -> answer -> check quotes
   |
   +-- web/egress.py   every connection goes through here, and private addresses are refused
```

Choices worth knowing:

- **Safety against SSRF.** Strangers paste links, so checking the link once is not enough: a page can redirect or
  load anything. Chromium and the page fetcher both go through a small proxy that checks every connection and connects
  to the exact IP it checked, which also stops DNS rebinding.
- **Events, not state.** Each run is an append-only list. The live screen, a refresh and an old report read the
  same list. The browser sends the last id it saw, so a lost connection never loses or repeats a step.
- **Search results are merged by rank** (reciprocal rank fusion), because scores from different sources mean different
  things. Passages are ranked with BM25, with a word splitter that also works for Telugu and Hindi.
- **Quotes are checked by code.** A claim without a word-for-word quote on its page is removed.
- **Good manners.** Scout obeys robots.txt, also after redirects, and sends one request a second to each site.
  Test users stay on the site you gave, use made-up details, and never press pay or delete-account buttons.

## Run it

Needs Python 3.13 and Node 22.

```bash
cd backend
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
playwright install chromium
cp .env.example .env                              # add your free Groq key
uvicorn app.main:app --port 8000
```

```bash
npm install
npm run dev                                       # http://localhost:3000
```

Open the site and press **Try it on our sample clinic**. That clinic has mistakes planted on purpose.

For much wider web search, free and on your own computer, start SearXNG with `docker compose up -d` and
put `SEARXNG_URL=http://localhost:8080` in `backend/.env`.

Tests: `cd backend && pytest`. They open real pages in Chromium, with a scripted stand-in for the AI model.

## Limits

- Research shows that AI-simulated users can differ from real people. Treat the report as a list of
  likely problems, and confirm big decisions with real users.
- Automatic checks find only some accessibility problems. Text over pictures and gradients is skipped, not guessed.
- Scout has no index of the whole web. Out of the box it uses Marginalia, Wikipedia, Hacker News, Crossref and GDELT.
  These are free but busy, and some refuse requests at times.
  For wide coverage, add SearXNG (above) or a Brave key. Marginalia's public key is for development only.
- A quote can be real and still be misread by the model. Open the page for anything important.
- Test users see text and layout, not pictures. Sites behind a login or a CAPTCHA will stop them.

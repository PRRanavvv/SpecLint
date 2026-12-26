# SpecLint

SpecLint reads a product spec and points out what it leaves out: who may do something, what happens when it fails, rules that contradict each other, and words nobody can test. Each issue quotes the sentence that caused it.

It works by rules, not by a language model. The same spec always gives the same report.

Demo: not deployed yet

![A spec about transferring a workspace, scored 45 out of 100, with four issues listed beside it](docs/speclint.png)

## What it does

- Scores a spec out of 100 and lists its issues, worst first.
- Keeps findings it is unsure about in a separate group that does not affect the score.
- Lets you fix an issue in the text, record a decision, or accept the risk until a date.
- Writes acceptance tests, a rewrite with the open questions marked, and a map from each sentence to its tests and issues.
- Takes the domain and the strictness into account. A missing permission rule weighs more in fintech than in an internal tool.

## How it works

1. `statements.py` splits the text into sentences, list items and table rows.
2. `clauses.py` reads each one as who, may or must, does what, to what, and under which condition.
3. `rules.py` and `contradictions.py` look for gaps in those clauses and for pairs that cannot both hold.
4. `analyzer.py` scores the result, and `acceptance.py` writes the tests.

The API is FastAPI with SQLite. The page is plain HTML, CSS and JavaScript with no build step. It opens with a sample report that `scripts/build_sample.py` writes with the real analyzer, so there is something to read while a sleeping server starts.

## Run it locally

You need Python 3.11 or newer.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m uvicorn backend.app.main:app --port 8000 --no-proxy-headers
```

On macOS or Linux, activate with `source .venv/bin/activate`. Then open http://127.0.0.1:8000.

To run the tests and the linter, which also need Node 20 or newer:

```powershell
pip install -r requirements-dev.txt
python -m pytest -q
ruff check .
```

After changing a rule or an example, write the sample again with `python -m scripts.build_sample`. A test fails if you forget.

[DEPLOY.md](DEPLOY.md) has the steps for hosting the page on Vercel and the API on Render.

## What is stored, and for how long

**In your browser**, until you clear the site's data: your last 12 runs with their text, your decisions and accepted risks, the theme, and a random key that stands for this browser.

**On the server**, for 30 days after the last change:

- your decisions and accepted risks, with the name and note you typed and the sentence they are about
- hashes of the key, the spec and its title

The spec itself is analyzed and not saved. The demo runs on Render's free plan, which wipes its disk whenever the service restarts or goes to sleep, so server records there usually last much less than 30 days. The copy in your browser stays.

To limit how often one visitor can ask, the server keeps the visitor's IP address in memory for about a minute. Vercel and Render keep their own request logs.

A share link holds the whole report after the `#`, which browsers do not send to the server. Anyone with the link can read it.

This is a public demo without accounts. Don't paste confidential specs.

## How well it works

An issue counts as found only when it is scored. Anything scored that the labels don't allow counts as a false alarm.

**Specs it had never seen.** Four batches were written and labelled before their first run. These are those first runs, before any rule was changed because of them.

| Batch | Specs | Issues found | False alarms | Good specs that passed | Actor and object read correctly |
|---|---|---|---|---|---|
| 1 | 24 | 27 of 32 | 1 | 8 of 9 | 20 of 23 |
| 2 | 24 | 31 of 32 | 2 | 6 of 8 | 20 of 23 |
| 3 | 20 | 20 of 21 | 2 | 5 of 7 | 17 of 19 |
| 4 | 20 | 18 of 23 | 2 | 8 of 10 | 15 of 19 |
| All | 88 | 96 of 108 | 7 | 27 of 34 | 72 of 84 |

**Specs the rules were tuned on.** All 224 specs in [tests/corpus](tests/corpus), the four batches included. These numbers show that nothing broke. They say nothing about new specs.

| Specs | Issues found | False alarms | Good specs that passed | Actor and object read correctly |
|---|---|---|---|---|
| 224 | 247 of 249 | 0 | 90 of 90 | 166 of 173 |

The same author wrote the rules, the specs and the labels, so even the first runs are kinder than an independent test.

<!-- HOLDOUT RESULT: goes here after the one run on tests/holdout.json. Report it as it is and don't tune to it. -->
**Holdout.** Not run yet.

## Known limitations

- **Contradictions are only partly detected.** SpecLint compares rules about the same action or the same thing. It misses conflicts that need counting or following events across sentences, such as:
  - "A team can have up to 8 players" and "Coaches can add a ninth".
  - "Drivers can edit the address" and "The address cannot be changed after dispatch. Drivers receive it at dispatch."
  - "Rooms are available only to residents" and "Visitors can book rooms".
- When a general ban meets a narrower permission, such as "Members can't change roles" and "Everyone can change their own role", the conflict is listed as worth checking and not scored.
- A high score means that no rule found a gap. It does not mean that the spec is right or complete.
- It reads English only, one feature at a time, up to 12,000 characters.
- It accepts some text that isn't a spec, such as a shopping list that starts with a verb.
- In long sentences it can take the wrong person or thing as the main one. The "Read as" line shows what it understood.
- The request limit counts per network address, so people behind one office connection share it. It assumes a single server process.

## License

[MIT](LICENSE), copyright 2026 Pranav Rana. The IBM Plex Sans font has its own [license](frontend/static/fonts/LICENSE.txt).

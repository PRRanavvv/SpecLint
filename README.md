# SpecLint

SpecLint reads a product spec and catches common gaps: nobody is named as allowed to do something, nothing says what happens when it fails, or a word can't be tested. Each issue quotes the sentence that caused it. It doesn't know your product, so it can't tell you everything that is missing.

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

On macOS or Linux, activate with `source .venv/bin/activate`. Then open http://127.0.0.1:8000. The landing page is at `/` and the tool is at `/app`.

The SpecLint results on the landing page are generated. After changing a rule or an example on that page, run `python -m scripts.build_landing`.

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

**Holdout.** Eleven specs of everyday products, six complete and five thin. The specs and the expected gaps were written before the run, without seeing any output, and SpecLint was run on them once.

| Holdout | Result |
|---|---|
| Complete specs that passed with no scored issue | 6 of 6 |
| Thin specs that were flagged | 5 of 5 |
| Expected gaps found | 2 of 20 |
| Contradictions found (part of the 20) | 0 of 2 |
| Clearly wrong critical issues | 1 |

In this small set it told thin specs from complete ones, but it named only 2 of the 20 gaps a person expected. Every spec, expectation and reported issue is in [tests/holdout-results.md](tests/holdout-results.md).

This was run before two fixes it led to: a reason at the end of a sentence ("so nobody messes it up") hid a contradiction, and "type in a promo code" was read without its object, which caused the wrong critical issue. The holdout has not been run again: once it has changed the rules, it is no longer a fair test of them.

**Why earlier results look much better.** On four earlier batches, the first runs found 96 of 108 expected issues. Those labels were written by the author of the rules, so they mostly ask for the gaps the rules look for. The holdout asks for what a person would want to know about each product, such as whether coupons can be combined. Take the holdout as the better guide. The batch results are in [tests/corpus](tests/corpus/README.md#results).

## Known limitations

- **It misses gaps that are specific to a product.** It looks for the same kinds of gaps in every spec. It won't ask whether coupons can be combined, what counts as low attendance, or what happens when a payment is due and the balance is too low.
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

[MIT](LICENSE), copyright 2026 Pranav Rana. The fonts have their own licenses: [Geologica](frontend/static/fonts/Geologica-LICENSE.txt) and [IBM Plex Sans](frontend/static/fonts/LICENSE.txt).

# SpecLint corpus

Each `.json` file is a list of labelled specs. `python -m tests.corpus.evaluate` scores the analyzer against them.

| Field | Meaning |
|---|---|
| `id`, `domain`, `title` | Identification. |
| `quality` | `good` (thorough, must compile), `bad` (real gaps) or `mixed`. |
| `spec` | The text, as a string or a list of lines. |
| `expect` | Rules that must be reported as scored issues. |
| `optional` | Rules where a careful reviewer could go either way. Never counted. |
| `must_not` | Rules this spec was chosen to catch as false positives. |
| `reading` | Expected `actor` and `object` of the main requirement. |
| `quotes` | For a rule, text that must appear in its evidence. |
| `same_as` | Another spec id that must give the same issues and score. |

Scoring is strict: any scored issue that is not in `expect` or `optional` is a false positive,
whether or not it is listed in `must_not`. An expected rule that only shows up under
"worth checking" counts as a miss, and is also listed separately.

The labels and the rules were written by the same author, so these numbers show regressions,
not independent accuracy. Use a holdout set in the same format for that.

## Rules

| Rule | Expected when |
|---|---|
| `primary_object` | An action is named but nothing says what it acts on. |
| `actor` | Behaviour is described and nobody is named as doing it. |
| `vague` / `file_types` | A quality or list is claimed with no way to check it. |
| `permission` | A sensitive action is open to a broad group with no limit on who. |
| `consent` | Someone receives ownership without a rule on accepting it. |
| `destructive` | A deletion is "confirmed" without saying whether it waits. |
| `lifecycle` | An invite, order, payment, booking or subscription is created with no end states. |
| `data_constraints` | New input is stored with no limits or validation. |
| `failure` | An action that changes data or calls out has no failure behaviour, or only for signing in. |
| `account_deletion` | An account, profile or workspace can be deleted and two or more of these are missing: a confirmation, a way back, what is kept. |
| `undefined_term` | A condition or limit depends on a word nobody defined, such as "important" or "spam". |
| `security` | A sensitive change has no audit, rate limit or abuse control. |
| `contradiction` | Two rules cannot both hold. |
| `pronoun` | "It" or "they" has more than one plausible target. |
| `shared_content`, `member_removal`, `protected_members`, `uploader_delete`, `shared_delete` | Ownership questions after deletion or removal. |
| `reset_link`, `reset_identity`, `password_reuse`, `auto_login`, `public_link` | Account and link safety. |
| `no_hard_rules` | Ruthless mode only: no must/cannot/only rule. |

## Files

| File | Specs | What it holds |
|---|---|---|
| `brief.json` | 20 | Cases built around the launch brief: extraction, substrings, contradictions. |
| `good.json` | 14 | Thorough specs that must compile. |
| `bad.json` | 17 | Specs with real gaps. |
| `format.json` | 12 | The same spec in different layouts. |
| `coverage.json` | 5 | Rules the other files did not reach. |
| `reviewer.json` | 68 | Problems an outside reviewer found, with variations in other domains. |
| `batch-1.json` to `batch-4.json` | 24, 24, 20, 20 | Written after the rules, then used to improve them. |

Each batch was labelled and committed before its first run, and `results/unseen-N-first-run.json` is
that first run. All four have since been used to improve the rules, so they are regression tests now
and say nothing about unseen specs. `results/unseen-N-baseline.json` and `results/baseline.json` are
the analyzer from before this work (commit 57f3ea7) on the same specs.

`results/phase-1.json` covers the first 68 specs after the rule fixes. `results/phase-2.json` covers all
136 after the batches were folded in. `results/phase-4.json` covers 213 with the reviewer's
cases and the fourth batch. `results/final-rules.json` covers all 224, after the last change to the rules.

`tests/test_rewrite.py` also runs every spec here through the rewrite: same score and issues, every
original word kept, nothing added but open questions, and no change when a rewrite is rewritten.

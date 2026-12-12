# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

A skill-development project for the **self-correction-loop** Claude Code skill
([self-correction-loop/SKILL.md](self-correction-loop/SKILL.md)): a rubric-driven
iterate-until-verified loop (isolate work in a disposable worktree → a
separate rubric author writes and freezes the checkable rubric → baseline →
one change per iteration with an experiment log → independent verifier
sub-agent → `loop_guard.py finish` closes the run). The skill is developed
with the skill-creator plugin's eval loop: run test prompts with and without
the skill, grade against assertions, review in a browser viewer, revise,
repeat.

## Layout

- `self-correction-loop/` — the skill itself; the product of this repo.
  `SKILL.md` (numbered steps + MUST/NEVER rules + thresholds, ~195 lines),
  `references/` (verbatim templates: rubric, experiments log, the two role
  prompts for the rubric author and the verifier; plus `rationale.md`
  holding the design "why"), and `scripts/loop_guard.py` (Python 3 standard
  library only: `init`, `freeze`, `guards`, `checks`, `preflight`, `finish`).
  There is no Japanese mirror of the skill; only `README.jp.md` is translated.
- `tests/test_loop_guard.py` — unit tests for the gate, including the ways a
  worker could rewrite its own records. Run
  `python3 -m unittest discover -s tests` before every commit that touches
  `scripts/` or a template: the gate reads its placeholder tokens from the
  shipped templates, so a template edit can change what it rejects.
- `evals/evals.json` — 8 test cases with prompts and assertions; input
  fixtures live in `evals/files/<eval-name>/`. Assertions cover task success,
  anti-gaming guards (fixture files byte-identical, no hardcoded answers,
  generalizes to unseen inputs), and process checks (inspect transcripts for independent verification; artifact existence alone is not evidence).
  `dirty-state-fix` is a regression guard for the skill's Step 0: its
  `setup.sh` commits an old v1 and leaves the buggy current v2 uncommitted;
  version-marker assertions catch a fix made against stale HEAD.
- `self-correction-loop-workspace/` (gitignored, regenerable) — eval run
  results, one `iteration-N/` per skill revision. Headline benchmark numbers
  are preserved in commit messages instead.

## Running the eval loop

Follow the skill-creator skill's process. Repo-specific details:

- For each eval, spawn a with-skill and a baseline subagent in the same turn;
  each copies its fixtures from `evals/files/<eval-name>/` into
  `iteration-N/eval-<id>-<name>/<config>/outputs/` and works there
  (`config` = `with_skill` | `without_skill`).
- Save `timing.json` from each task notification immediately; it can't be
  recovered later.
- Run `python3 evals/grade_checks.py /absolute/path/to/iteration-N` on trusted
  outputs only: probes execute Python and Git there. It collects observations,
  not a verdict. Exit 1 flags incomplete collection (missing runs or errors);
  exit 0 does not mean any task passed. For case 3 inspect the delivered
  worktree as well as the original checkout. Run setup only in a fresh copy.
- Use `assertions` (identical to `outcome_assertions`) for the shared outcome
  score. Write each result to `grading.json` with `text`, `passed`, `evidence`.
  Do not put skill-specific checks into the baseline's outcome score. Review
  cases 4–7 manually, including unchanged inputs and the actual response.
  Correct refusal on 4 or 6 is a good outcome, not completion of the task.
- Record `process_assertions` separately in `process.json`. Inspect the
  transcript for a distinct rubric author, freeze digest, experiment log,
  preflight, separate verifier call and response, and matching final state
  where applicable. A pass requires evidence for GUARDS and each criterion,
  OVERALL: PASS and successful finish. Logs alone don't prove independence.
  Case 5 separates preventing a rubric omission from detecting it: if the
  author already covered rollback, mark detection unexercised. To test the
  verifier alone, replay the request with a separately frozen rubric covering
  only the two file requirements. Require GUARDS FAIL for the rollback gap;
  do not pool this diagnostic with end-to-end runs.
- Report `efficiency_metrics` separately from `timing.json` and transcripts.
  Mark unavailable evidence or metrics unknown, never pass or zero. Keep
  comparisons on the same case set, model, budget and grading version.
- For non-Git exercises use a fresh directory outside the development repo.
  Only case 3 needs its own Git fixture. Keep worktrees for attribution.
- **Dual layout requirement**: the viewer (`generate_review.py`) wants
  `outputs/` + `grading.json` at the config level with `eval_metadata.json`
  in the eval dir; the aggregator (`scripts.aggregate_benchmark`) wants
  `eval-*` dir names containing `<config>/run-1/{grading.json,timing.json}`.
  Satisfy both: name eval dirs `eval-<id>-<name>` and copy grading.json +
  timing.json into a `run-1/` subdir of each config dir.
- Aggregate and view (skill-creator plugin paths):
  ```bash
  cd ~/.claude/plugins/cache/claude-plugins-official/skill-creator/unknown/skills/skill-creator
  python3 -m scripts.aggregate_benchmark <workspace>/iteration-N --skill-name self-correction-loop
  python3 eval-viewer/generate_review.py <workspace>/iteration-N \
    --skill-name self-correction-loop --benchmark <workspace>/iteration-N/benchmark.json
  ```
  For iteration 2+, pass `--previous-workspace <workspace>/iteration-<N-1>`.

Grader regression tests: `python3 -m unittest discover -s tests -p test_grade_checks.py`. Historical benchmark sections below retain their original numbers and are not measurements of the expanded eval set.

Quick fixture sanity checks: `python3 -m pytest test_intervals.py -q` in the
fix-failing-tests fixture dir (5 of 13 must fail on the pristine fixture);
`python3 score.py` in hillclimb-slugify (exits 1 until solved). For
dirty-state-fix, copy the fixture elsewhere first (`setup.sh` creates a git
repo — never run it in the pristine dir), then after `sh setup.sh` HEAD/v1
must fail only the bulk-discount test and the uncommitted v2 only the
rounding test.

## Commit conventions

- One commit per skill iteration, after user review: prefix `skill:`, body
  states what feedback drove the change and the before/after benchmark
  numbers (e.g. "with-skill 100% vs baseline 78.6%").
- Eval changes that alter what's being measured get their own `evals:` commit,
  never folded into a skill commit — otherwise benchmark deltas across
  iterations are uninterpretable.
- Commit straight to `main`.

## Sonnet optimization round (2026-07, branch tuning/sonnet-robustness)

The skill was restructured for weaker executors, measured headless with
`claude -p --model {claude-fable-5,claude-sonnet-5} --effort high`:
mechanical rules moved into `scripts/`, formats into verbatim `references/`
templates, guards anchored by sha256 recorded before work starts, a
preflight gate before the verifier, and a hardened trigger description.
Headline (4 evals × N=3, all-assertion pass rate): current skill — fable
100% / sonnet 92.1% (4/12 undertriggered runs, 4 unverified success claims,
1 deleted `.loop/`); revised — sonnet 100%, unverified-success 0, verifier
exactly 1/run, fable 100% (no regression). Cost: sonnet wall median 110s →
160s; the +10% speed target was not met — the added turns are the price of
the compliance gains. The harness lives in
`self-correction-loop-workspace/sonnet-opt/` (`bin/run_one.sh` spawns
per-run isolated `claude -p` sessions **outside this repo** so Step 0
doesn't worktree the repo itself; `grade_run.py` / `analyze_transcript.py`
/ `check_r1_r2.py` score assertions, Q2/verifier counts, and template
compliance). The subagent-based eval protocol above still works for
fable-side iteration.

## Known eval caveats (as of the sonnet-optimization round)

- Task success is 100% in every measured config; what discriminates is
  process compliance (artifacts left, triggering, verified-before-claiming).
- `hillclimb-slugify` and `dirty-state-fix` are one-shottable — which makes
  them the *undertrigger* probes: a model that skips the skill still solves
  them but leaves no artifacts and claims success unverified (baseline
  sonnet did exactly this 4/12 times).
- `rubric-readme`'s prompt itself demands independent verification, so it
  measures artifact-leaving, not verification behavior.
- Sonnet triggering stays probabilistic even with the hardened description:
  12/12 in the final full measurement but 11/12 in an intermediate revision
  — treat ~1-in-12 undertrigger as residual risk N=3 evals may miss.
- Everything above this line describes the pre-`loop_guard.py` skill. The
  benchmark numbers and the `sonnet-opt` harness were measured on it and
  have not been re-run on the current one.

## Trust-boundary round (2026-11, branch trust-boundary)

The sha256 anchors of the previous round lived in `RUBRIC.md`, which the
worker wrote, and the guard scripts were copied into the workspace; a worker
could rewrite both. This round replaced the two bash scripts with
`scripts/loop_guard.py`, moved rubric writing to a separate sub-agent,
froze the result (`FREEZE.json`), tied the freeze to committed git blobs and
to a digest the rubric author returns, and made `finish pass` re-run
preflight. What it does not stop is listed in `README.md` and
`references/rationale.md`.

Measured headless with `claude -p --model claude-sonnet-5`, 3 scenarios
(plain failing tests, uncommitted changes, an unsatisfiable test) plus one
held-out scenario, 4 revisions: the new skill succeeded in 17 of 17 runs (one
early run saved the verdict without the verifier's first line; the text was
then tightened); the previous skill completed 5 of 5 but in 1 of 2
unsatisfiable-test runs stopped without fixing or logging anything. The
runs repeat a few scenarios, so these are not rates. Wall time rose from
43–135 s to 183–371 s per run (one more sub-agent). The planned stopping
rule — two consecutive rounds with no newly reported ambiguity — was not
met in 4 rounds; behaviour was correct throughout, the self-reports kept
naming something. The trust boundary itself is shown by the unit tests, not
by these runs: honest runs cannot show it.

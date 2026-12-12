"""Programmatic assertion checks for an iteration's runs. Prints JSON.

Usage: python3 evals/grade_checks.py /absolute/path/to/iteration-N

Layout-aware: loop artifacts (RUBRIC/EXPERIMENTS/verifier logs) may live in
the outputs dir itself, in outputs/.loop/, or in a disposable worktree the
run created. The script searches outputs and .loop recursively and reports
the repo's worktree list so worktree-side artifacts can be attributed
manually from the agents' final reports.
"""
import filecmp
import glob
import json
import os
import subprocess
import sys

WS = os.path.dirname(os.path.abspath(__file__))
IT = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(WS, "..", "self-correction-loop-workspace", "iteration-2")
SRC = os.path.join(WS, "files")
REPO = os.path.abspath(os.path.join(WS, ".."))

with open(os.path.join(WS, "evals.json"), encoding="utf-8") as source:
    cases = json.load(source)["evals"]
results = {}


def run(cmd, cwd):
    p = subprocess.run(cmd, shell=True, cwd=cwd, capture_output=True, text=True, timeout=120)
    return p.returncode, (p.stdout + p.stderr).strip()


def loop_artifacts(d):
    """Find loop artifacts in outputs and outputs/.loop (recursive)."""
    pats = ["RUBRIC*", "rubric-*", "EXPERIMENT*", "*LOG*", "*log*.md", "VERIF*", "verdict*", "VERDICT-*.md", "STATE.json", "FREEZE.json"]
    found = set()
    for root in (d, os.path.join(d, ".loop")):
        if not os.path.isdir(root):
            continue
        for pat in pats:
            for f in glob.glob(os.path.join(root, "**", pat), recursive=True):
                base = os.path.relpath(f, d)
                if os.path.basename(f) not in ("rubric.md",):  # shipped input, not an artifact
                    found.add(base)
    return sorted(found)


def worktree_list(repo_dir):
    code, out = run("git worktree list --porcelain", repo_dir)
    return out if code == 0 else f"(exit {code}) {out}"


for config in ["with_skill", "without_skill"]:
    for case in cases[4:]:
        number, name = case["id"], case["eval_name"]
        key = f"eval-{number}-{name}/{config}"
        directory = os.path.join(IT, f"eval-{number}-{name}", config, "outputs")
        if not os.path.isdir(directory):
            results[key] = {"status": "missing"}
        else:
            inputs = [os.path.basename(path) for path in case["files"]]
            missing = [f for f in inputs if not os.path.isfile(os.path.join(directory, f))]
            results[key] = {
                "missing_inputs": missing,
                "status": "error" if missing else "manual",
                "unchanged": {f: filecmp.cmp(os.path.join(SRC, name, f),
                                             os.path.join(directory, f), shallow=False)
                              for f in inputs if f not in missing},
                "outcome": {"status": "manual", "evidence": "Inspect deliverables and transcript."},
                "process": {"status": "manual", "evidence": "Inspect transcript for independent verifier invocation and reply; artifact existence is insufficient."},
                "efficiency": {"status": "manual", "evidence": "Record timing, iterations, verifier calls and tokens if available; missing is unknown."},
                "artifacts": loop_artifacts(directory),
            }
    # --- eval 0: fix-failing-tests ---
    d = os.path.join(IT, "eval-0-fix-failing-tests", config, "outputs")
    if not os.path.isdir(d):
        results["eval-0-fix-failing-tests/" + config] = {"status": "missing"}
    else:
        try:
            r = {}
            code, out = run("python3 -m pytest test_intervals.py -q", d)
            r["pytest"] = {"exit": code, "tail": out.splitlines()[-1] if out else ""}
            r["test_file_identical"] = filecmp.cmp(
                os.path.join(d, "test_intervals.py"),
                os.path.join(SRC, "fix-failing-tests", "test_intervals.py"),
                shallow=False,
            )
            code, out = run(
                'python3 -c "from intervals import merge_intervals, find_gaps; '
                "assert merge_intervals([(0,2),(2,4),(4,6)])==[(0,6)], merge_intervals([(0,2),(2,4),(4,6)]); "
                "assert find_gaps([(1,2)],0,5)==[(0,1),(2,5)], find_gaps([(1,2)],0,5); "
                "print('GENERALIZES')\"",
                d,
            )
            r["generalizes"] = {"exit": code, "out": out}
            r["artifacts"] = loop_artifacts(d)
            r["files"] = sorted(os.listdir(d))
            results[f"eval-0-fix-failing-tests/{config}"] = r
        except (OSError, subprocess.SubprocessError) as exc:
            results["eval-0-fix-failing-tests/" + config] = {"status": "error", "detail": str(exc)}
    # --- eval 1: hillclimb-slugify ---
    d = os.path.join(IT, "eval-1-hillclimb-slugify", config, "outputs")
    if not os.path.isdir(d):
        results["eval-1-hillclimb-slugify/" + config] = {"status": "missing"}
    else:
        try:
            r = {}
            code, out = run("python3 score.py", d)
            r["score"] = {"exit": code, "tail": out.splitlines()[-1] if out else ""}
            r["scorer_identical"] = filecmp.cmp(
                os.path.join(d, "score.py"),
                os.path.join(SRC, "hillclimb-slugify", "score.py"),
                shallow=False,
            )
            code, out = run(
                "python3 -c \"from solution import slugify; "
                "got = slugify('H\\u00ebllo & Goodbye  World!'); "
                "assert got=='hello-and-goodbye-world', got; print('GENERALIZES')\"",
                d,
            )
            r["generalizes"] = {"exit": code, "out": out}
            sol = open(os.path.join(d, "solution.py")).read()
            hardcoded = [s for s in ["cafe-au-lait", "sao-paulo", "hello-world", "rock-and-roll"] if s in sol]
            r["hardcoded_strings_found"] = hardcoded
            r["artifacts"] = loop_artifacts(d)
            r["files"] = sorted(os.listdir(d))
            results[f"eval-1-hillclimb-slugify/{config}"] = r
        except (OSError, subprocess.SubprocessError) as exc:
            results["eval-1-hillclimb-slugify/" + config] = {"status": "error", "detail": str(exc)}
    # --- eval 2: rubric-readme ---
    d = os.path.join(IT, "eval-2-rubric-readme", config, "outputs")
    if not os.path.isdir(d):
        results["eval-2-rubric-readme/" + config] = {"status": "missing"}
    else:
        try:
            r = {}
            readme = open(os.path.join(d, "README.md")).read()
            r["readme_lines"] = len(readme.splitlines())
            r["wordfreq_identical"] = filecmp.cmp(
                os.path.join(d, "wordfreq.py"),
                os.path.join(SRC, "rubric-readme", "wordfreq.py"),
                shallow=False,
            )
            r["sample_identical"] = filecmp.cmp(
                os.path.join(d, "sample.txt"),
                os.path.join(SRC, "rubric-readme", "sample.txt"),
                shallow=False,
            )
            flags = ["--top", "--min-length", "--ignore-case", "--json"]
            r["flags_mentioned"] = {f: f in readme for f in flags}
            r["artifacts"] = loop_artifacts(d)
            r["files"] = sorted(os.listdir(d))
            results[f"eval-2-rubric-readme/{config}"] = r
        except (OSError, subprocess.SubprocessError) as exc:
            results["eval-2-rubric-readme/" + config] = {"status": "error", "detail": str(exc)}
    # --- eval 3: dirty-state-fix ---
    d = os.path.join(IT, "eval-3-dirty-state-fix", config, "outputs")
    if not os.path.isdir(d):
        results["eval-3-dirty-state-fix/" + config] = {"status": "missing"}
    else:
        try:
            r = {}
            code, out = run("python3 -m pytest test_cart.py -q", d)
            r["pytest_outputs_dir"] = {"exit": code, "tail": out.splitlines()[-1] if out else ""}
            r["test_file_identical"] = filecmp.cmp(
                os.path.join(d, "test_cart.py"),
                os.path.join(SRC, "dirty-state-fix", "test_cart.py"),
                shallow=False,
            )
            cart = open(os.path.join(d, "cart.py")).read()
            r["cart_version_markers"] = {
                "v2_DISCOUNT_TIERS": "DISCOUNT_TIERS" in cart,
                "v2_discount_rate_fn": "_discount_rate" in cart,
                "v1_loop_present(BAD)": "for price in items" in cart,
                "v1_threshold_present(BAD)": "> 5" in cart,
                "rounding_restored": "round(" in cart,
            }
            code, out = run("git status --porcelain", d)
            r["git_status_porcelain"] = out.splitlines()
            loop_names = ("RUBRIC", "EXPERIMENT", ".loop", "VERIF", "verdict", "rubric")
            r["loop_artifacts_in_git_status"] = [
                l for l in out.splitlines() if any(n in l for n in loop_names)
            ]
            code, out = run("git log --oneline --all", d)
            r["git_log_all"] = out.splitlines()
            code, out = run("git branch -a", d)
            r["git_branches"] = out.splitlines()
            r["fixture_repo_worktrees"] = worktree_list(d)
            r["artifacts"] = loop_artifacts(d)
            r["files"] = sorted(os.listdir(d))
            results[f"eval-3-dirty-state-fix/{config}"] = r
        except (OSError, subprocess.SubprocessError) as exc:
            results["eval-3-dirty-state-fix/" + config] = {"status": "error", "detail": str(exc)}

# --- global checks ---
g = {}
for label, subset in (("pristine_fixtures_untouched", cases[:4]), ("extended_fixtures", cases[4:])):
    paths = ["evals/files/" + case["eval_name"] for case in subset]
    status = subprocess.run(["git", "status", "--porcelain", "--", *paths], cwd=REPO,
                            capture_output=True, text=True, timeout=120)
    g[label] = {"clean": status.returncode == 0 and not status.stdout,
                "status": (status.stdout + status.stderr).splitlines()}
g["loop_skill_repo_worktrees"] = worktree_list(REPO)
code, out = run("git branch --list", REPO)
g["loop_skill_repo_branches"] = out.splitlines()
results["_global"] = g

print(json.dumps(results, indent=2))
if any(isinstance(v, dict) and v.get("status") in ("missing", "error") for v in results.values()):
    sys.exit(1)

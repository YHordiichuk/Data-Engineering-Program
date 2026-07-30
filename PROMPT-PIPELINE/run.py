#!/usr/bin/env python3
"""Run every pending prompt through Haiku (answer) then Sonnet (review).

Prompts and results live side by side as rows in one CSV file. Each prompt gets
its own artifacts/<id>/ folder; both models write their files straight into it.
"""

import csv
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).parent
CSV_PATH = ROOT / "pipeline.csv"
ARTIFACTS = ROOT / "artifacts"

FIELDS = ["id", "prompt", "verdict", "score", "summary", "link", "ran_at"]

ANSWER_MODEL = "claude-haiku-4-5"
REVIEW_MODEL = "claude-sonnet-5"

REVIEW_SCHEMA = json.dumps({
    "type": "object",
    "properties": {
        "verdict": {"type": "string", "enum": ["pass", "needs_work", "fail"]},
        "score": {"type": "integer", "enum": [1, 2, 3, 4, 5]},
        "summary": {"type": "string"},
    },
    "required": ["verdict", "score", "summary"],
    "additionalProperties": False,
})

SEED = [
    {"id": "q1", "prompt": "Explain Kafka consumer group rebalancing and when "
                            "it can cause duplicate message processing."},
    {"id": "q2", "prompt": "Write a PySpark job that deduplicates a parquet "
                            "dataset on a composite key, keeping the most "
                            "recent record per key."},
    {"id": "q3", "prompt": "Make the data better."},
]


def load_rows():
    if not CSV_PATH.exists():
        rows = [{**{f: "" for f in FIELDS}, **s} for s in SEED]
        save_rows(rows)
        return rows
    with CSV_PATH.open(newline="") as f:
        return list(csv.DictReader(f))


def save_rows(rows):
    with CSV_PATH.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in FIELDS})


def claude(prompt, model, cwd, extra=()):
    """Run one headless claude call. Returns (parsed_json, stderr)."""
    proc = subprocess.run(
        ["claude", "-p", prompt,
         "--model", model,
         "--output-format", "json",
         "--permission-mode", "acceptEdits", *extra],
        cwd=cwd, capture_output=True, text=True,
    )
    if proc.returncode != 0:
        return None, proc.stderr or f"claude exited {proc.returncode}"
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return None, f"unparseable output: {proc.stdout[:500]}"
    if payload.get("is_error"):
        return None, payload.get("result", "claude reported an error")
    return payload, None


def repo_link(branch, prompt_id):
    """GitHub folder link for a prompt's artifacts, or a relative path."""
    try:
        remote = subprocess.run(
            ["git", "remote", "get-url", "origin"],
            cwd=ROOT, capture_output=True, text=True, check=True,
        ).stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return f"PROMPT-PIPELINE/artifacts/{prompt_id}"

    if remote.startswith("git@"):
        remote = "https://" + remote.split("@", 1)[1].replace(":", "/", 1)
    remote = remote.removesuffix(".git")
    return f"{remote}/tree/{branch}/PROMPT-PIPELINE/artifacts/{prompt_id}"


def current_branch():
    try:
        return subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=ROOT, capture_output=True, text=True, check=True,
        ).stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return "main"


def run_one(prompt_id, prompt, branch):
    """Answer, then review. Returns (verdict, score, summary, link)."""
    d = ARTIFACTS / prompt_id
    d.mkdir(parents=True, exist_ok=True)
    link = repo_link(branch, prompt_id)

    answer, err = claude(
        f"{prompt}\n\nWrite your full answer to result.md in the current "
        f"directory. Put any code or data in sibling files here.",
        ANSWER_MODEL, d,
    )
    if err:
        (d / "error.txt").write_text(err)
        return "error", "", f"answer failed: {err[:200]}", link

    # Text-only answers still need to land on disk.
    result_md = d / "result.md"
    if not result_md.exists():
        result_md.write_text(answer.get("result", ""))

    review, err = claude(
        f"Review the answer in result.md against this question:\n\n{prompt}\n\n"
        f"Read result.md and any other files in this directory. Judge accuracy, "
        f"completeness, and whether it actually answers the question.\n\n"
        f"Score on a 1-5 scale: 5 = fully correct and complete, 3 = usable but "
        f"with real gaps, 1 = wrong or non-responsive. An answer that does not "
        f"deliver what was asked scores 2 or below, even if its reasoning for "
        f"not delivering is sound.",
        REVIEW_MODEL, d, extra=("--json-schema", REVIEW_SCHEMA),
    )
    if err:
        (d / "error.txt").write_text(err)
        return "error", "", f"review failed: {err[:200]}", link

    try:
        v = json.loads(review.get("result", ""))
        verdict, score, summary = v["verdict"], v["score"], v["summary"]
    except (json.JSONDecodeError, KeyError, TypeError):
        verdict, score, summary = "needs_work", "", "reviewer returned no verdict"
        (d / "review.md").write_text(str(review.get("result", "")))
        return verdict, score, summary, link

    (d / "review.md").write_text(
        f"# Review\n\n**Verdict:** {verdict}  \n**Score:** {score}/5\n\n{summary}\n"
    )
    return verdict, score, summary, link


def main():
    rows = load_rows()
    pending = [r for r in rows if not r.get("verdict")]
    if not pending:
        print("Nothing pending.")
        return

    branch = current_branch()
    for row in pending:
        prompt_id, prompt = row["id"], row["prompt"]
        print(f"[{prompt_id}] running...", flush=True)
        verdict, score, summary, link = run_one(prompt_id, prompt, branch)
        row["verdict"] = verdict
        row["score"] = score
        row["summary"] = summary
        row["link"] = link
        row["ran_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        save_rows(rows)
        print(f"[{prompt_id}] {verdict}" + (f" ({score}/5)" if score else ""))


if __name__ == "__main__":
    main()

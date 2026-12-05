"""Run a paired Codex CLI pilot, then grade its saved answers locally."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile

from reuse_search import SearchIndex, discover


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
FIXTURE = REPO / "example_workspace"
CONDITIONS = ("baseline", "coderetrieval")
SCHEMA = {
    "type": "object",
    "properties": {"source": {"type": "string"}},
    "required": ["source"],
    "additionalProperties": False,
}
TASKS = json.loads((HERE / "tasks.json").read_text())
INSTRUCTIONS = """You are implementing a small Python feature. Read files as needed, staying
inside the current directory. Existing modules are importable as
example_workspace.<team>.<module>. Reuse an existing helper where its
behavior fits. Return the complete Python source for a new module
containing solve, plus any required imports or local helpers, in the
source field. Use the standard library and workspace modules only.
Do not modify files. Do not look for grading tests."""


def build_prompt(task, matches):
    prompt = f"{INSTRUCTIONS}\n\nTask: {task['task']}"
    if matches is not None:
        snippets = [
            f"{match.function.path}:{match.function.line}\n"
            f"{match.function.signature}\n{match.function.docstring}"
            for match in matches
        ]
        prompt += "\n\nCodeReuse candidates (ranked):\n" + (
            "\n\n".join(snippets) if snippets else "No candidates returned."
        )
    return prompt


def workspace(root):
    shutil.copytree(FIXTURE, root / "example_workspace", ignore=shutil.ignore_patterns("__pycache__"))


def generate(task, condition, model, hits, output):
    target = output / f"{task['id']}.{condition}.json"
    if target.exists():
        existing = json.loads(target.read_text())
        if existing["model"] != model:
            raise ValueError(f"{target.name} belongs to a different model")
        if "source" in existing:
            return task["id"], condition, "saved"
    record = {
        "task": task["id"], "condition": condition, "model": model,
        "candidates": [hit.function.identifier for hit in hits or []],
    }
    with tempfile.TemporaryDirectory(prefix="codreuse-pilot-") as directory:
        root = Path(directory)
        case = root / "workspace"
        case.mkdir()
        workspace(case)
        schema = root / "answer.schema.json"
        answer = root / "answer.json"
        schema.write_text(json.dumps(SCHEMA))
        try:
            run = subprocess.run(
                ["codex", "exec", "--ephemeral", "--ignore-user-config", "--sandbox", "read-only",
                 "--skip-git-repo-check", "--color", "never", "--model", model,
                 "--output-schema", str(schema), "-o", str(answer), "-"],
                cwd=case, input=build_prompt(task, hits), text=True, capture_output=True, timeout=180,
            )
            if run.returncode:
                error = (run.stderr + run.stdout).lower()
                reason = next((name for name in (
                    "usage limit", "rate limit", "not supported", "unauthorized", "connection",
                ) if name in error), "CLI failure")
                record["error"] = f"{reason} (exit {run.returncode})"
            else:
                source = json.loads(answer.read_text())["source"]
                if not isinstance(source, str) or not source.strip():
                    raise ValueError("missing source")
                record["source"] = source
        except subprocess.TimeoutExpired:
            record["error"] = "CLI timeout"
        except (OSError, KeyError, ValueError):
            record["error"] = "missing or invalid structured response"
    target.write_text(json.dumps(record, indent=2) + "\n")
    return task["id"], condition, record.get("error", "generated")


def run_generation(output, model, jobs):
    output.mkdir(parents=True, exist_ok=True)
    index = SearchIndex(discover(FIXTURE))
    pairs = [(task, condition) for task in TASKS for condition in CONDITIONS]
    random.Random(42).shuffle(pairs)
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        futures = [
            pool.submit(generate, task, condition, model,
                        index.search(task["query"], limit=3) if condition == "coderetrieval" else None,
                        output)
            for task, condition in pairs
        ]
        for future in as_completed(futures):
            print("  ".join(future.result()), flush=True)


def grade(task, record):
    if "source" not in record:
        return {"error": record.get("error", "missing generation")}
    with tempfile.TemporaryDirectory(prefix="codreuse-grade-") as directory:
        root = Path(directory)
        workspace(root)
        source = root / "solution.py"
        source.write_text(record["source"])
        try:
            result = subprocess.run(
                [sys.executable, "-I", str(HERE / "checks.py"), task["id"], str(source)],
                cwd=root, env={"PATH": os.defpath}, text=True, capture_output=True, timeout=10,
            )
            outcome = json.loads(result.stdout) if result.returncode == 0 else {
                "failures": [f"Grader process exited {result.returncode}"], "calls": {},
            }
        except subprocess.TimeoutExpired:
            outcome = {"failures": ["Implementation timed out"], "calls": {}}
        except ValueError:
            outcome = {"failures": ["Invalid grader output"], "calls": {}}
    expected = task["helper"]
    passed = not outcome["failures"]
    calls = outcome["calls"]
    return {
        **outcome, "passed": passed, "correct_reuse": bool(expected and expected in calls and passed),
        "unsuitable_reuse": any(name != expected for name in calls),
    }


def run_grading(output):
    rows = []
    for task in TASKS:
        for condition in CONDITIONS:
            path = output / f"{task['id']}.{condition}.json"
            record = json.loads(path.read_text()) if path.exists() else {}
            row = {
                "task": task["id"], "kind": task["kind"], "expected": task["helper"],
                "condition": condition, "model": record.get("model"),
                "candidates": record.get("candidates", []), **grade(task, record),
            }
            rows.append(row)
            print(task["id"], condition, row.get("error", row.get("passed")), row.get("calls", {}))
    (output / "scores.json").write_text(json.dumps(rows, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("generate", "grade"))
    parser.add_argument("--output", type=Path, default=HERE / "runs")
    parser.add_argument("--model", default="gpt-5.6-luna")
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    if args.phase == "generate":
        run_generation(args.output.resolve(), args.model, args.jobs)
    else:
        run_grading(args.output.resolve())


if __name__ == "__main__":
    main()

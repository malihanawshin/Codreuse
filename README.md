# Codreuse

Codreuse is a software reuse search prototype for Python. When you need to implement a feature, describe it in a few words to find functions already available in a codebase. Each result shows where the function lives and which terms matched, so you can inspect the implementation before deciding whether to reuse it.

[Open the live dashboard](https://codreuse.vercel.app/) · [Try a search in the Click repository](https://codreuse.vercel.app/?repo=https%3A%2F%2Fgithub.com%2Fpallets%2Fclick&q=get+current+context)

## Search a repository

1. Paste the URL of a public GitHub repository into the dashboard and select **Load repository**.
2. Search for the functionality you need, such as “get current context” or “parse a version string.”
3. Expand **View source** to inspect a candidate, or open its file and line on GitHub.

The dashboard opens with a demo workspace containing nine functions across three simulated teams. Use it to compare the holiday-aware `last_business_day` helper with `last_weekday`, which only accounts for weekends.

## How it works

Codreuse uses Python’s abstract syntax tree (AST) to extract public functions and methods, their signatures, and docstrings without executing repository code. It splits identifiers such as `last_business_day` into words and uses BM25 to rank candidates by keyword relevance. The dashboard uses Flask, Jinja, HTML, and CSS. The CLI uses Python’s standard library.

The hosted dashboard indexes the default branch of public GitHub repositories. It supports up to 700 Python files and 8 MiB of Python source, with additional archive-size limits. Files over 256 KiB and files that cannot be parsed are skipped. Use the CLI on a local checkout to search larger or private repositories.

## Screenshot

![Codreuse dashboard showing ranked Python function matches from the public pallets/click repository](docs/images/codreuse-dashboard.png)

## Run locally

Run these commands from the repository root. Use Python 3.12 for the dashboard.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m flask --app app run
```

Open [the local dashboard](http://127.0.0.1:5000/).

The CLI requires Python 3.10 or newer. Pass it the directory you want to search. Add `--json` for machine-readable results.

```sh
python3 reuse_search.py example_workspace "last business day accounting for holidays"
python3 reuse_search.py /path/to/checkout "parse a version string" --top 3 --json
```

## Retrieval benchmark

The pilot uses seven hand-written tasks with a known reusable function and two tasks with no suitable function. The Benchmark tab shows per-task results. Run `python3 benchmark.py` to reproduce the comparison locally.

| Search method | Correct first result | Correct result in top three | Tasks with no suitable function that still got suggestions |
| --- | ---: | ---: | ---: |
| Function-name overlap | 5/7 | 6/7 | 1/2 |
| Signature and docstring BM25 | 7/7 | 7/7 | 1/2 |

Both methods suggested a helper for the Excel export task even though the workspace has no Excel writer. BM25 returned a CSV writer with overlapping terms. The pilot measures how well each method ranks candidates in the sample workspace. Actual reuse and behavioral correctness would require a separate evaluation.

## Upcoming features

- **Branch, tag, and commit selection** so searches can target a release or a specific revision and source links can point to the exact indexed commit.
- **Path and symbol filters** to narrow results to a package, module, or class in a multi-package repository.
- **Semantic search and relevance thresholds** to find candidates described in different words and reduce suggestions when evidence for reuse is weak.
- **Evaluation on real repositories** using historical implementation tasks to measure whether giving a coding assistant retrieved candidates improves reuse while preserving test results.

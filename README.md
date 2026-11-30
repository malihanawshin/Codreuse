# Code Reuse Search

A dependency-free Python CLI that helps developers and coding assistants find existing functions across a workspace before implementing a feature. Search with a short task description and get ranked candidates with their file locations, signatures, docstrings, and matched terms.

## Dashboard

The web demo searches the bundled sample libraries, supports library filters and expandable source code, and includes a benchmark view with per-task results. It uses the same Python ranker as the CLI.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m flask --app app run
```

Open [localhost:5000](http://127.0.0.1:5000).

### Deploy to Vercel

Import the GitHub repository in Vercel with its root set to the directory containing `app.py`. Select the Flask framework preset if it is not picked up automatically. The app uses Vercel's Python runtime with no custom build command, database, or API keys. The hosted demo searches only the bundled sample libraries.

Alternatively, run `vercel deploy` for a preview from the project directory using an authenticated Vercel CLI (48.2.10 or newer). See the [Vercel Flask guide](https://vercel.com/docs/frameworks/backend/flask).

## Quick start

Requires Python 3.10 or newer. Run these commands from the repository root.

```sh
python3 reuse_search.py example_workspace "last business day of the month accounting for public holidays"
python3 reuse_search.py example_workspace "remove duplicates preserving order" --top 1 --json
python3 benchmark.py
```

Point the first argument at the parent directory of several Python libraries to search them together. The CLI uses Python's AST to extract public functions and methods without importing the files. It splits identifiers such as `last_business_day` into words, then applies BM25 to signatures and docstrings. The default output shows the first line of each docstring. The JSON output includes the complete docstring.

The calendar query ranks the holiday-aware `last_business_day` ahead of `last_weekday`, which only handles weekends. Both appear as candidates, so the caller can inspect their requirements and behavior before reusing either one.

## Retrieval pilot

The bundled workspace contains nine functions across three simulated teams. The benchmark runs seven queries with a labeled reusable function and two queries without one. It compares function-name keyword overlap against BM25 over signatures and docstrings.

| Method | Correct first result | Correct result in top three | No-fit queries with suggestions |
| --- | ---: | ---: | ---: |
| Function name overlap | 5/7 | 6/7 | 1/2 |
| Signature and docstring BM25 | 7/7 | 7/7 | 1/2 |

The Excel workbook query still retrieves a CSV export helper. Its overlapping terms explain the ranking, but the helper cannot meet the requested format. Ranking scores indicate lexical relevance and require a suitability check.

The examples and queries are hand-authored, and the rankers differ in both indexed fields and scoring. This pilot measures retrieval on a synthetic workspace. A follow-up could use historical tasks from real repositories and test whether presenting retrieved interfaces to the same coding assistant leads to more correct reuse while preserving behavioral test passes.

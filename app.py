"""Serve the Code Reuse Search demo dashboard."""

from collections import Counter
from inspect import getblock
from pathlib import Path
import tokenize

from flask import Flask, render_template, request

from benchmark import evaluate
from reuse_search import SearchIndex, discover, words


app = Flask(__name__, static_folder="public", static_url_path="")
WORKSPACE = Path(__file__).resolve().parent / "example_workspace"
FUNCTIONS = discover(WORKSPACE)
LIBRARIES = Counter(function.path.split("/", 1)[0] for function in FUNCTIONS)
INDEXES = {"": SearchIndex(FUNCTIONS)}
for library in LIBRARIES:
    INDEXES[library] = SearchIndex(
        [function for function in FUNCTIONS if function.path.startswith(f"{library}/")]
    )

DEMOS = (
    ("Business days", "Find the last business day of a month, accounting for public holidays."),
    ("Deduplicate values", "Remove duplicate values but preserve first appearance."),
    ("Export CSV", "Serialize a table with a header row and return CSV text."),
)


def source_excerpt(function):
    with tokenize.open(WORKSPACE / function.path) as source:
        return "".join(getblock(source.readlines()[function.line - 1:])).rstrip()


@app.get("/")
def search_page():
    query = request.args.get("q", DEMOS[0][1]).strip()
    library = request.args.get("library", "")
    if library not in INDEXES:
        library = ""
    error = None
    results = []
    if len(query) > 240:
        error = "Keep the search description to 240 characters or fewer."
    elif not words(query):
        error = "Enter a short description of the function you need."
    else:
        results = [(match, source_excerpt(match.function)) for match in INDEXES[library].search(query)]
    return render_template(
        "search.html", query=query, library=library, libraries=LIBRARIES, demos=DEMOS,
        function_count=len(FUNCTIONS), results=results, error=error,
    )


@app.get("/benchmark")
def benchmark_page():
    return render_template("benchmark.html", report=evaluate())

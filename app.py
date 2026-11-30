"""Serve the Code Reuse Search demo dashboard."""

from collections import Counter
from inspect import getblock
from io import StringIO
from pathlib import Path
import tokenize
from urllib.parse import quote

from flask import Flask, render_template, request

from benchmark import evaluate
from github_workspace import RepositoryError, github_workspace, repository_slug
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


def source_excerpt(function, remote):
    if remote is None:
        with tokenize.open(WORKSPACE / function.path) as source:
            lines = source.readlines()
    else:
        lines = StringIO(remote.sources[function.path], newline=None).readlines()
    snippet = "".join(getblock(lines[function.line - 1:])).rstrip()
    if len(snippet) > 6000:
        return snippet[:6000] + "\n# Source preview truncated"
    return snippet


@app.get("/")
def search_page():
    repo_link = request.args.get("repo", "").strip()
    query = request.args.get("q", "" if repo_link else DEMOS[0][1]).strip()
    library = request.args.get("library", "")
    if library not in INDEXES:
        library = ""
    slug = ""
    remote = None
    repository_error = None
    error = None
    results = []
    if repo_link:
        try:
            slug = repository_slug(repo_link)
            remote = github_workspace(slug)
        except RepositoryError as exc:
            repository_error = str(exc)
    if not repository_error and query:
        if len(query) > 240:
            error = "Keep the search description to 240 characters or fewer."
        elif not words(query):
            error = "Enter a short description of the function you need."
        else:
            index = remote.index if remote else INDEXES[library]
            for match in index.search(query):
                function = match.function
                source_url = (
                    f"https://github.com/{slug}/blob/HEAD/{quote(function.path)}#L{function.line}"
                    if remote else None
                )
                results.append((match, source_excerpt(function, remote), source_url))
    return render_template(
        "search.html", query=query[:240], library=library, libraries=LIBRARIES, demos=DEMOS,
        function_count=len(FUNCTIONS), results=results, error=error, repo_link=repo_link[:250],
        slug=slug, remote=remote, repository_error=repository_error,
    )


@app.get("/benchmark")
def benchmark_page():
    return render_template("benchmark.html", report=evaluate())

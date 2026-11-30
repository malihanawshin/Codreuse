"""Find reusable Python functions by searching their documented interfaces."""

import argparse
import ast
from collections import Counter
from dataclasses import asdict, dataclass
import json
import math
import os
from pathlib import Path
import re
import tokenize


IGNORED_DIRECTORIES = {".git", ".venv", "__pycache__", "build", "dist", "venv"}
WORD = re.compile(r"[A-Z]+(?=[A-Z][a-z]|[^A-Za-z]|$)|[A-Z]?[a-z]+|\d+")
STOP_WORDS = {"a", "an", "and", "as", "by", "def", "for", "in", "of", "or", "the", "to", "with"}


def words(text):
    tokens = (word.lower() for word in WORD.findall(text))
    return [word for word in tokens if word not in STOP_WORDS]


@dataclass(frozen=True)
class Function:
    path: str
    line: int
    name: str
    signature: str
    docstring: str

    @property
    def identifier(self):
        return f"{self.path}::{self.name}"


class FunctionVisitor(ast.NodeVisitor):
    def __init__(self, path):
        self.path = path
        self.classes = []
        self.functions = []

    def visit_ClassDef(self, node):
        self.classes.append(node.name)
        self.generic_visit(node)
        self.classes.pop()

    def visit_FunctionDef(self, node):
        if any(name.startswith("_") for name in [*self.classes, node.name]):
            return
        name = ".".join([*self.classes, node.name])
        prefix = "async def" if isinstance(node, ast.AsyncFunctionDef) else "def"
        signature = f"{prefix} {name}({ast.unparse(node.args)})"
        if node.returns is not None:
            signature += f" -> {ast.unparse(node.returns)}"
        self.functions.append(
            Function(self.path, node.lineno, name, signature, ast.get_docstring(node) or "")
        )

    visit_AsyncFunctionDef = visit_FunctionDef


def functions_in_source(source, relative_path):
    visitor = FunctionVisitor(relative_path)
    visitor.visit(ast.parse(source, filename=relative_path))
    return visitor.functions


def discover(root):
    if not root.is_dir():
        raise ValueError(f"workspace is not a directory: {root}")
    functions = []
    for directory, subdirs, filenames in os.walk(root):
        subdirs[:] = sorted(set(subdirs) - IGNORED_DIRECTORIES)
        for filename in sorted(filenames):
            path = Path(directory) / filename
            if path.suffix != ".py" or path.is_symlink():
                continue
            relative_path = path.relative_to(root).as_posix()
            try:
                with tokenize.open(path) as source:
                    functions.extend(functions_in_source(source.read(), relative_path))
            except (SyntaxError, UnicodeError, OSError) as error:
                raise ValueError(f"could not index {relative_path}: {error}") from error
    return functions


@dataclass(frozen=True)
class Match:
    function: Function
    score: float
    terms: tuple[str, ...]


class SearchIndex:
    """Rank public definitions with BM25 over signatures and docstrings."""

    def __init__(self, functions):
        self.documents = [
            (function, Counter(words(f"{function.signature} {function.docstring}")))
            for function in functions
        ]
        self.frequencies = Counter(
            term for _, counts in self.documents for term in counts
        )
        self.average_length = (
            sum(counts.total() for _, counts in self.documents) / len(self.documents)
            if self.documents else 1
        )

    def search(self, query, limit=3):
        query_terms = set(words(query))
        size = len(self.documents)
        matches = []
        for function, counts in self.documents:
            terms = tuple(sorted(query_terms.intersection(counts)))
            if not terms:
                continue
            normalization = 1.5 * (0.25 + 0.75 * counts.total() / self.average_length)
            score = sum(
                math.log1p((size - self.frequencies[term] + 0.5)
                           / (self.frequencies[term] + 0.5))
                * counts[term] * 2.5 / (counts[term] + normalization)
                for term in terms
            )
            matches.append(Match(function, score, terms))
        return sorted(matches, key=lambda item: (-item.score, item.function.identifier))[:limit]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path, help="directory to search recursively")
    parser.add_argument("query", help="natural-language description of the needed functionality")
    parser.add_argument("--top", type=int, default=3, help="maximum number of results")
    parser.add_argument("--json", action="store_true", help="emit machine-readable results")
    args = parser.parse_args()
    if args.top < 1:
        parser.error("--top must be at least 1")
    if not words(args.query):
        parser.error("query must contain at least one searchable term")
    try:
        matches = SearchIndex(discover(args.workspace)).search(args.query, args.top)
    except ValueError as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
    if args.json:
        print(json.dumps([asdict(match) for match in matches], indent=2))
    elif not matches:
        print("No keyword matches.")
    else:
        for rank, match in enumerate(matches, start=1):
            function = match.function
            print(f"{rank}. {function.path}:{function.line}  (score {match.score:.2f})")
            print(f"   {function.signature}")
            if function.docstring:
                print(f"   {function.docstring.splitlines()[0]}")
            print(f"   Matched terms: {', '.join(match.terms)}")


if __name__ == "__main__":
    main()

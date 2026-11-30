"""Measure retrieval on synthetic tasks and expose unsuitable matches."""

import json
from pathlib import Path

from reuse_search import SearchIndex, discover, words


def rank_by_name(functions, query):
    query_terms = set(words(query))
    hits = [
        (len(query_terms.intersection(words(function.name))), function.identifier)
        for function in functions
    ]
    return [identifier for count, identifier in sorted(hits, key=lambda hit: (-hit[0], hit[1]))
            if count][:3]


def evaluate():
    root = Path(__file__).resolve().parent
    cases = json.loads((root / "benchmark_cases.json").read_text(encoding="utf-8"))
    functions = discover(root / "example_workspace")
    index = SearchIndex(functions)
    known = {function.identifier for function in functions}
    for case in cases:
        if case["expected"] is not None and case["expected"] not in known:
            raise ValueError(f"benchmark refers to unknown function {case['expected']}")

    rankers = {
        "Function name overlap": lambda query: rank_by_name(functions, query),
        "Signature and docstring BM25": lambda query: [
            match.function.identifier for match in index.search(query)
        ],
    }
    positives = sum(case["expected"] is not None for case in cases)
    negatives = len(cases) - positives
    report = []
    for name, rank in rankers.items():
        first = top_three = unsuitable_suggestions = 0
        rows = []
        for case in cases:
            query, expected = case["query"], case["expected"]
            results = rank(query)
            winner = results[0] if results else None
            if expected is None:
                unsuitable_suggestions += bool(results)
                outcome = "no suitable function"
            else:
                first += winner == expected
                top_three += expected in results
                outcome = f"expected rank {results.index(expected) + 1}" if expected in results else "miss"
            rows.append({"query": query, "expected": expected, "winner": winner, "outcome": outcome})
        report.append({
            "name": name, "first": first, "top_three": top_three,
            "unsuitable_suggestions": unsuitable_suggestions, "rows": rows,
        })
    return {"rankers": report, "positives": positives, "negatives": negatives}


def main():
    report = evaluate()
    for ranker in report["rankers"]:
        print(f"\n{ranker['name']}")
        for row in ranker["rows"]:
            print(f"  {row['query']}\n    {row['outcome']}; top result: {row['winner'] or 'none'}")
        positives, negatives = report["positives"], report["negatives"]
        print(f"  Hits at 1: {ranker['first']}/{positives} | Hits at 3: {ranker['top_three']}/{positives}")
        print(f"  Tasks without a suitable function that returned suggestions: "
              f"{ranker['unsuitable_suggestions']}/{negatives}")


if __name__ == "__main__":
    main()

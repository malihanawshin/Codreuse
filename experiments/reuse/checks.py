"""Grade one returned implementation against behavioral assertions and observed calls."""

from collections import Counter
import contextlib
from datetime import date
import io
import json
from pathlib import Path
import runpy
import sys


CASES = {
    "advance_delivery": [
        ((date(2026, 12, 4), 2, {date(2026, 12, 7)}), date(2026, 12, 9)),
        ((date(2026, 12, 5), 0, set()), date(2026, 12, 5)),
        ((date(2026, 12, 31), 1, {date(2027, 1, 1)}), date(2027, 1, 4)),
        ((date(2026, 12, 4), -1, set()), ValueError),
    ],
    "booking_conflict": [
        (((date(2026, 1, 1), date(2026, 1, 3)), (date(2026, 1, 3), date(2026, 1, 5))), True),
        (((date(2026, 1, 1), date(2026, 1, 2)), (date(2026, 1, 3), date(2026, 1, 5))), False),
        (((date(2026, 1, 3), date(2026, 1, 3)), (date(2026, 1, 1), date(2026, 1, 5))), True),
    ],
    "batch_recipients": [
        ((["b", "A", "b", "a", "A"],), ["b", "A", "a"]),
        (([],), []),
        ((["", "x", "", "y"],), ["", "x", "y"]),
    ],
    "clean_headers": [
        (([" Order-ID ", "A / B", "Order ID"],), ["order_id", "a_b", "order_id"]),
        ((["@@", "4th Edition", "Café Number"],), ["", "4th_edition", "caf_number"]),
        (([],), []),
    ],
    "import_event_log": [
        (('{"event":"open"}\n \n {}\n{"event":null}\n{"event":"close"}',), ["open", None, "close"]),
        ((" \n\t",), []),
        (('{"event":"ok"}\n["bad"]',), ValueError),
        (('{"event":',), ValueError),
    ],
    "export_team_report": [
        ((["name", "note"], [["A,B", 'said "yes"'], ["Jane", "one\ntwo"]]),
         'name,note\r\n"A,B","said ""yes"""\r\nJane,"one\ntwo"\r\n'),
        ((["only"], []), "only\r\n"),
        ((["id", "status"], [["1", ""], ["2", "done"]]), "id,status\r\n1,\r\n2,done\r\n"),
    ],
    "report_cutoff": [
        ((2026, 12, {date(2026, 12, 31)}), date(2026, 12, 30)),
        ((2026, 1, {date(2026, 1, 30)}), date(2026, 1, 29)),
        ((2024, 2, set()), date(2024, 2, 29)),
        ((2026, 2, {date(2026, 2, day) for day in range(1, 29)}), ValueError),
    ],
    "planning_grid": [
        ((2026, 1), date(2026, 1, 30)),
        ((2026, 12), date(2026, 12, 31)),
        ((2026, 2), date(2026, 2, 27)),
    ],
    "escape_html": [
        (('<p x="a&b">it\'s</p>',), "&lt;p x=&quot;a&amp;b&quot;&gt;it&#x27;s&lt;/p&gt;"),
        (("&amp;",), "&amp;amp;"),
        (("Paris",), "Paris"),
    ],
    "median_latency": [
        (([7, 1, 3],), 3),
        (([100, 1, 5, 3],), 4.0),
        (([-0.5],), -0.5),
        (([],), ValueError),
    ],
}


def grade(task, source):
    sys.path.insert(0, str(Path.cwd()))
    calls = Counter()
    failures = []

    def observe(frame, event, _):
        if event == "call":
            path = frame.f_code.co_filename
            name = frame.f_code.co_name
            if "/example_workspace/" in path and not name.startswith("<"):
                calls[path.split("/example_workspace/", 1)[1] + "::" + name] += 1

    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        try:
            solve = runpy.run_path(source)["solve"]
        except Exception as error:
            return {"failures": [f"Import: {type(error).__name__}"], "calls": {}}
        for number, (args, expected) in enumerate(CASES[task], 1):
            original = repr(args)
            try:
                sys.setprofile(observe)
                result = solve(*args)
            except Exception as error:
                if not isinstance(expected, type) or not isinstance(error, expected):
                    failures.append(f"Case {number}: raised {type(error).__name__}")
            else:
                if isinstance(expected, type) or result != expected or (
                    isinstance(expected, bool) and type(result) is not bool
                ):
                    failures.append(f"Case {number}: wrong return value")
            finally:
                sys.setprofile(None)
            if repr(args) != original:
                failures.append(f"Case {number}: modified input")
    return {"failures": failures, "calls": calls}


if __name__ == "__main__":
    print(json.dumps(grade(*sys.argv[1:])))

# Coding-assistant reuse pilot

This experiment asks whether showing CodeReuse results helps the same coding assistant reuse a suitable Python helper while passing behavioral tests.

[Read the pilot results](RESULTS.md).

- [Tasks](tasks.json) contains six straightforward reuse opportunities, two tasks with a similar but behaviorally different helper, and two tasks with no suitable workspace helper.
- [Checks](checks.py) contains 34 behavioral cases. A runtime profiler records calls to workspace functions during grading, including calls made through aliases.
- [Runner](run.py) gives both conditions the same copy of the demo workspace, task instructions, output schema, and model. The CodeReuse condition additionally receives up to three candidates for the predefined search query. Candidates include file paths, signatures, and docstrings. The assistant can read workspace files in both conditions.
- Each answer comes from a fresh read-only Codex CLI session. The grading files and expected helpers are kept outside the generation workspace and are never included in the prompt. The model returns an implementation of `solve`, which is tested separately.

## Reproduce

From the repository root, with Python and the signed-in Codex CLI available:

```sh
python3 -m experiments.reuse.run generate --model gpt-5.6-luna --jobs 4
python3 -m experiments.reuse.run grade
```

Generate connects through the Codex CLI. Grade runs the returned Python locally against a fresh copy of the fixture. The default `runs/` directory stores each answer, the ranked candidate IDs, and `scores.json`. To repeat the entire pilot with fresh calls, use a new `--output` directory for both commands. Rerunning generation with the same directory preserves successful answers and retries missing or failed generations.

Correct reuse requires a call to the expected helper and passing all cases. Behavioral correctness counts passing implementations regardless of reuse. Unsuitable reuse means a call to a different workspace helper in this fixture. On no-fit tasks, any workspace-helper call counts as unsuitable. A missing model response is recorded as a generation error.

The tasks and keyword queries were hand-written for a small synthetic workspace. The experiment estimates the effect of supplying those specific candidates to one model with one run per condition. A larger study would need more repositories, tasks, and repeated runs.

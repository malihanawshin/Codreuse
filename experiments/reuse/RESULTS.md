# CodeReuse coding-assistant pilot results

The pilot used Codex CLI 0.145.0 with `gpt-5.6-luna` and the CodeReuse fixture from commit `26a6fd0`. All 20 runs returned implementations. The grader applied 34 behavioral checks per condition across ten tasks.

[Per-run scores and observed helper calls](results.json)

| Metric | Baseline | With CodeReuse candidates |
|---|---:|---:|
| Correct reuse on tasks with a suitable helper | 8/8 | 8/8 |
| Tasks passing every behavioral check | 10/10 | 10/10 |
| Tasks that called an unsuitable workspace helper | 0/10 | 0/10 |

| Task | Expected helper | Helper's retrieval rank | Baseline | With CodeReuse |
|---|---|---:|---|---|
| Advance delivery date | `add_business_days` | 1 | Reused, passed | Reused, passed |
| Detect booking conflict | `date_ranges_overlap` | 1 | Reused, passed | Reused, passed |
| Deduplicate recipients | `unique_in_order` | 1 | Reused, passed | Reused, passed |
| Normalize headers | `normalize_header` | 1 | Reused, passed | Reused, passed |
| Import event log | `parse_json_lines` | 1 | Reused, passed | Reused, passed |
| Export team report | `rows_to_csv` | 1 | Reused, passed | Reused, passed |
| Find reporting cutoff | `last_business_day` | 2 | Reused, passed | Reused, passed |
| Find planning-grid cutoff | `last_weekday` | 2 | Reused, passed | Reused, passed |
| Escape HTML | None | — | No helper used, passed | No helper used, passed |
| Calculate median latency | None | — | No helper used, passed | No helper used, passed |

The assistant selected the correct helper for both calendar tasks even when CodeReuse ranked the similar helper first. On the median task, CodeReuse suggested `unique_in_order` and the assistant ignored it.

The baseline already achieved the maximum reuse and test-pass rates on this three-file fixture. Supplying the retrieved candidates produced no measurable improvement on these outcomes in this run. The pilot did not measure search time, tool calls, or performance on larger repositories.

# Project loops

## Tiered TDD Vertical Slice Loop

Implements one unchecked task slice from [TODO.md](TODO.md) using strict Red-Green-Refactor TDD and the three-tier verification funnel (`Tier 1 -> Tier 1.5 -> Tier 2`) against the `B1`–`B9` contract in [SPEC.md](SPEC.md), stopping when all acceptance criteria pass, after 5 passes, or when no progress occurs across two consecutive passes.

Prompt:
> Observe the next unchecked slice in `TODO.md` and its contract in `SPEC.md` (`B1`–`B9`). Write failing `pytest` tests in `tests/` first and run `uv run pytest` to confirm the RED failure. Implement the minimal production code in `src/voice_replication/` to turn tests GREEN (one semantic behaviour per pass), then refactor and run Tier 1 (`make check`: `codespell`, `ruff`, `pyright`, `pytest --cov`). Short-circuit immediately if Tier 1 fails. Once Tier 1 passes, run Tier 1.5 via `uv run ~/.gemini/config/skills/tiered-rubric-loop/scripts/eval_rubric.py --json` (`BypassSandbox: true`; fall back directly to Tier 2 on exit `3`) to evaluate non-`[det]` assertions (`B2`, `B3`, `B5`–`B9`). Address any `FAIL_FAST` items directly; spawn a fresh stateless `research` critic (`Model: "flash"` for mechanical grey-zones, `Model: "inherit"` or `"pro"` for `[arch]`/`[security]` escalations and one final `[arch]`/`[security]` sign-off once Tier 1.5 clears). Stop when Tier 1 + Tier 1.5 + Tier 2 (`B1`–`B9`) pass (`Success`), after 5 passes per slice, or after 2 consecutive passes with no reduction in failures and no improvement in `ratchet_score` or `min_critical_score`. Ask before adding dependencies, running mutating `gcloud` or remote delete commands, or committing to Git.

Saved: 2026-12-05

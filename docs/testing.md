# Testing, Rubrics, and Loop Verification (`voice-replication`)

This document explains how iterative Test-Driven Development (TDD), the three-tier verification rubric (`Tier 1 -> Tier 1.5 -> Tier 2`), and bounded agent loops (`tiered-rubric-loop` / `loopy`) work together in this repository.

## Table of Contents

- [Loop Architecture (`Observe -> Choose -> Act -> Verify -> Record -> Stop`)](#loop-architecture-observe---choose---act---verify---record---stop)
- [Three-Tier Verification Gate (`Tier 1 -> Tier 1.5 -> Tier 2`)](#three-tier-verification-gate-tier-1---tier-15---tier-2)
- [Tier 1 Deterministic Mechanical Gate (`make check`)](#tier-1-deterministic-mechanical-gate-make-check)
- [Tier 1.5 Calibrated Decision Rubric (`eval_rubric.py`)](#tier-15-calibrated-decision-rubric-eval_rubricpy)
- [Tier 2 Stateless Semantic Critic (`B1`–`B9`)](#tier-2-stateless-semantic-critic-b1b9)
- [Circuit Breaker Trio & Continuous Ratchet](#circuit-breaker-trio--continuous-ratchet)
- [Test Suite Structure](#test-suite-structure)
- [Test Doubles & Offline Isolation](#test-doubles--offline-isolation)
- [Live API Smoke Testing](#live-api-smoke-testing)

## Loop Architecture (`Observe -> Choose -> Act -> Verify -> Record -> Stop`)

Development and maintenance in this repository follow the **Tiered TDD Vertical Slice Loop** saved in [LOOPS.md](../LOOPS.md). Rather than writing large batches of unverified code, every feature or bug fix executes as a bounded, repeatable loop over vertical slices tracked in [TODO.md](../TODO.md):

1. **Observe**: Read the next unchecked `[ ]` vertical slice in [TODO.md](../TODO.md) and its behavioural contract (`B1`–`B9`) in [SPEC.md](../SPEC.md).
2. **Choose (The One-Change Rule)**: Select **one semantic behaviour** to implement or fix in the current pass so any regression is immediately attributable.
3. **Act (Red -> Green -> Refactor)**:
   - **RED**: Write or update the `pytest` unit/integration test in `tests/` first and run `uv run pytest` to confirm the expected failure.
   - **GREEN**: Write the minimal production code in `src/voice_replication/` required to make the test pass. Never weaken a test or alter the verification oracle to manufacture a pass.
   - **REFACTOR**: Clean up duplication, docstrings, and type annotations while keeping tests green.
4. **Verify (Three-Tier Funnel)**: Run Tier 1 (`make check`), screen non-`[det]` assertions in Tier 1.5 (`eval_rubric.py --json`), and run the Tier 2 Stateless Semantic Critic selectively on grey-zone escalations and final `[arch]` / `[security]` sign-off.
5. **Record**: Track the pass delta, `ratchet_score` (mean `P(yes)`), and `min_critical_score` (`weakest_critical_id`) in the loop receipt (and mark completed tasks `[x]` in [TODO.md](../TODO.md)).
6. **Stop**: Halt immediately when the target gate is met or when any circuit breaker trips.

## Three-Tier Verification Gate (`Tier 1 -> Tier 1.5 -> Tier 2`)

To minimise token burn while preventing subtle architectural regressions and self-grading bias, verification flows through three escalating stages with **strict short-circuiting**:

- **Short-Circuit Rule**: Tier 1 runs first at **\$0 API cost** in `<5` seconds. If any Tier 1 check (`codespell`, `ruff`, `pyright`, or `pytest --cov`) fails, the loop **short-circuits immediately** and returns to `Act` before running Tier 1.5 or Tier 2.
- **Fast Triage (`Tier 1.5`)**: Non-`[det]` assertions are scored in a single prefill pass (~150–250 ms, `0` output tokens) using `gemini-decision-1`, filtering out obvious omissions (`FAIL_FAST`) and closing mechanical/editorial checks (`[mech]`, `[docs]`) without waking a subagent.
- **Stateless Critic Isolation (`Tier 2`)**: Only grey-zone escalations and `[arch]` / `[security]` assertions (for final sign-off once Tier 1.5 clears) wake a **fresh, stateless `research` subagent** with zero builder conversation history.

## Tier 1 Deterministic Mechanical Gate (`make check`)

Run the complete Tier 1 gate with a single command:

```bash
make check
```

| Check ID | Tool | Command | Pass Criterion |
| :--- | :--- | :--- | :--- |
| **T1.1** | **codespell** | `uv run codespell -s` | `0` spelling mistakes across `src/`, `tests/`, `examples/`, and `*.md` |
| **T1.2** | **ruff** | `uv run ruff check --fix .` | `0` lint, import-sorting (`I`), modern Python 3.13 (`UP`), or bugbear (`B`) violations |
| **T1.3** | **pyright** | `uv run pyright` | `0` static type errors across `src/` and `tests/` |
| **T1.4** | **pytest** | `uv run pytest -m "not live" --cov=voice_replication` | 100% of unit/integration tests pass with `>=85%` total line coverage |

## Tier 1.5 Calibrated Decision Rubric (`eval_rubric.py`)

Tier 1.5 reads the canonical tagged `B1`–`B9` table directly from [SPEC.md](../SPEC.md) via the optional `tiered-rubric-loop` skill (`~/.gemini/config/skills/tiered-rubric-loop/scripts/eval_rubric.py`). Contributors or CI runners without that local skill installed can skip Tier 1.5 and proceed directly from Tier 1 (`make check`) to Tier 2:

```bash
# Offline dry-run check (verifies B1-B9 parsing, tag routing, and target file attachment at $0 cost)
uv run --offline ~/.gemini/config/skills/tiered-rubric-loop/scripts/eval_rubric.py --dry-run --json

# Live calibrated scoring against gemini-decision-1 (requires outbound network & GEMINI_API_KEY)
uv run ~/.gemini/config/skills/tiered-rubric-loop/scripts/eval_rubric.py --json
```

### Exit Codes & Routing Thresholds

| Outcome / Exit Code | Meaning | Loop Action |
| :--- | :--- | :--- |
| **`PASS`** (`P(yes) >= 0.90`, `confidence >= 0.80`, `[mech]`/`[docs]`) | High-confidence mechanical pass with no truncated evidence | **Terminal pass** (no Tier 2 subagent needed) |
| **`PROVISIONAL_ARCH_PASS`** (`P(yes) >= 0.90`, `confidence >= 0.80`, `[arch]`/`[security]`) | Provisional pass pending deep reasoning check | Held for **one** final Tier 2 (`Model: "inherit"` / `"pro"`) sign-off once Tier 1.5 exits `0` |
| **`FAIL_FAST`** (`P(yes) <= 0.20`, `confidence >= 0.80`) | Clear omission or regression detected | Returned directly to `Act` (`exit 1`) without spending a Tier 2 subagent turn |
| **`ESCALATE_L2_FLASH` / `ESCALATE_L2_ARCH`** (`0.20 < P(yes) < 0.90` or `confidence < 0.80`) | Uncertain / grey-zone assertion (`exit 1`) | Escalates only those specific `Bi` IDs to Tier 2 (`flash` for `[mech]`, `inherit`/`pro` for `[arch]`/`[security]`) |
| **Exit `0`** | All evaluated items are `PASS` or `PROVISIONAL_ARCH_PASS` | Run final Tier 2 review on `final_l2_arch_ids` (if non-empty) or declare **`Success`** |
| **Exit `2` / `3`** | `2`: Rubric parse/spec error; `3`: Missing key or `429` quota/spend cap | Fix spec (`2`) or degrade gracefully to `Tier 1 -> Tier 2` (`3`) |

## Tier 2 Stateless Semantic Critic (`B1`–`B9`)

The canonical 9-row `B1`–`B9` table lives in [SPEC.md](../SPEC.md#testing-strategy--loopy--tdd-execution-architecture) as the single source of truth so rubric definitions never drift across documents. Assertions are routed across tiers by tag:

| Tag Group | Rubric IDs | Verification Path |
| :--- | :--- | :--- |
| **`[det]` (Deterministic)** | `B1`, `B4` | Verified directly by Tier 1 (`make check`, `tests/test_audio.py`); skipped by `eval_rubric.py`. |
| **`[mech]` / `[docs]` (Mechanical & Editorial)** | `B7`, `B9` | Terminal `PASS` in Tier 1.5 (`eval_rubric.py`) at `P(yes) >= 0.90`, `confidence >= 0.80`; grey-zones escalate to Tier 2 (`Model: "flash"`). |
| **`[arch]` / `[security]` (Architecture & Hygiene)** | `B2`, `B3`, `B5`, `B6`, `B8` | Screened in Tier 1.5 (`FAIL_FAST` on `<= 0.20`), then signed off by **one** fresh stateless `research` Critic (`Model: "inherit"` or `"pro"`). |

## Circuit Breaker Trio & Continuous Ratchet

Every autonomous loop run enforces three hard stopping conditions:

1. **Target Gate (`Success`)**: Tier 1 (`make check`) passes, Tier 1.5 exits `0`, and all `[arch]` / `[security]` assertions clear their final Tier 2 review (`B1`–`B9` green).
2. **Budget Cap (`Exhausted`)**: Maximum **4–5 passes** per vertical slice.
3. **Stall Detector (`No progress`)**: Trips the circuit breaker and escalates to the user if neither failing assertion count decreases nor `ratchet_score` (mean `P(yes)`) / `min_critical_score` (`weakest_critical_id` for `[arch]`/`[security]`) improves across **2 consecutive passes**.

## Test Suite Structure

| Test File | Module Under Test | Key Scenarios Verified |
| :--- | :--- | :--- |
| [tests/conftest.py](../tests/conftest.py) | Shared Fixtures | Deterministic 16-bit PCM sine-wave WAV generator (`generate_sine_wav`) for arbitrary sample rates, channels, and durations |
| [tests/test_models.py](../tests/test_models.py) | `config.py`, `models.py` | `Settings` defaults, `VOICE_REP_*` cross-repo precedence, `AudioStats` 24kHz/10–30s properties, `VoiceRecord` 365d stateful vs 7d stateless TTL math, `VoiceCatalogue` CRUD, and `DialogueScript` YAML validation |
| [tests/test_audio.py](../tests/test_audio.py) | `audio.py` | Real `ffprobe` stream inspection, real `ffmpeg` resampling from 48kHz stereo to 24kHz mono `pcm_s16le` WAV, `--trim-start`/`--trim-end` slicing, duration bounds, and `.mp3` export |
| [tests/test_consent.py](../tests/test_consent.py) | `consent.py` | Locale consent phrase lookup, punctuation-insensitive word similarity scoring, and `gemini-3.5-transcribe` verification pass/fail handling |
| [tests/test_client.py](../tests/test_client.py) | `client.py` | Stateful (`store=True`) and stateless (`store=False`) voice replication payloads, Voice Design (`type="prompted"`) preview saving, remote CRUD, and single/multi-speaker TTS payloads |
| [tests/test_storage.py](../tests/test_storage.py) | `storage.py` | Atomic `voices.json` persistence, GCS `push` (`STANDARD` on `voices.json`, `COLDLINE` on `.wav` clips), GCS `pull` workspace restore, and attributed `gcloud` command generation |
| [tests/test_cli.py](../tests/test_cli.py) | `cli.py` | All 12 `voice-rep` CLI subcommands across `--dry-run`, `--json`, human Rich tables, and `stderr` remediation hints |

## Test Doubles & Offline Isolation

- **Real Local Media Tools**: `tests/test_audio.py` invokes the actual `/usr/bin/ffmpeg` and `/usr/bin/ffprobe` binaries against synthetic sine-wave `.wav` files generated in `tmp_path` so codec and filter regressions are caught immediately.
- **Injected Cloud Fakes**: `VoiceReplicationClient` and `GCSBackupManager` accept optional `client` / `storage_client` constructor parameters, allowing `pytest` to verify exact request payloads and storage class assignments offline at \$0 cost in `<5` seconds.

## Live API Smoke Testing

Once `.env` is populated with a valid `GEMINI_API_KEY` and your audio files are prepared:

```bash
# 1. Verify dry-run payload generation first
make speak TEXT="Testing live synthesis." ALIAS=Kore FLAGS="--dry-run --json"

# 2. Run a live synthesis call using a prebuilt Studio voice or your replicated voice alias
make speak TEXT="Hello! Gemini 3.8 Flash TTS is live." ALIAS=Kore OUT=output/smoke_test.mp3
```

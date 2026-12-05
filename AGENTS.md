# Project Rules & Agent Context: `voice-replication`

This repository contains the codebase for **`voice-replication` (`voice-rep`)** — a Python 3.13 library and Agent-Aware CLI for personal voice replication, biometric consent verification, voice design, multi-speaker speech synthesis, and regional Google Cloud Storage (GCS) backup using the Gemini 3.8 Speech Generation (TTS) and Interactions APIs.

---

## 1. Reference Material & Mandatory Reading

### External Reference Documentation

- **Gemini Voice Replication & Voice Design**: https://aistudio.google.com/docs/voice-replication
- **Gemini Speech Generation (TTS)**: https://ai.google.dev/gemini-api/docs/speech-generation
- **Gemini Interactions API**: https://ai.google.dev/gemini-api/docs/interactions

### Repository Specifications & Core Docs

Before making architectural or behavioural changes, inspect:

- [`SPEC.md`](SPEC.md) — Canonical functional specification, CLI exit code contract, and the **Tagged Three-Tier Semantic Rubric (`B1`–`B9`)**.
- [`LOOPS.md`](LOOPS.md) — Autonomous verification loop definition (`Tiered TDD Vertical Slice Loop`), circuit breaker rules, and Tier 1 -> Tier 1.5 -> Tier 2 gate commands.
- [`README.md`](README.md) — Setup, workflow walkthroughs, `Makefile` targets, and CLI command reference.
- [`docs/architecture-and-walkthrough.md`](docs/architecture-and-walkthrough.md) — Architecture Decision Records (ADRs 1–6) and component blueprint.
- [`docs/testing.md`](docs/testing.md) — Unit/CLI test coverage matrix and three-tier verification workflow.
- [`deployment/README.md`](deployment/README.md) — GCP API enablement, IAM permissions, and `COLDLINE` + `STANDARD` GCS storage provisioning.

---

## 2. General & Python Standards

- **Language**: Use English (UK) spelling in all documentation, code comments, and user-facing CLI text (`initialise`, `normalise`, `synthesise`, `catalogue`, `behaviour`).
- **Relative Links Only**: NEVER use `file:///` URI paths in markdown files or responses; always use relative repository paths (e.g. [`SPEC.md`](SPEC.md)).
- **Python & Tooling**:
  - Target **Python >= 3.13**, managed via `uv` and [`pyproject.toml`](pyproject.toml).
  - Use strict modern PEP 585 & PEP 604 type annotations (`list[str]`, `dict[str, Any]`, `str | None`). Never import `List`, `Dict`, `Optional`, `Tuple`, or `Union` from `typing`.
  - Include top-of-module docstrings in every `.py` file explaining purpose, value, and mechanics.

---

## 3. Gemini Model & SDK Invariants (NEVER Downgrade)

- **SDK**: Exclusively use `google-genai >= 2.30.1`. Never use deprecated `google-generativeai` or legacy `generate_content` calls where the Interactions API is supported.
- **Models**:
  - **Default High-Expressivity TTS, Voice Replication & Voice Design**: `gemini-3.8-flash-tts`
  - **Low-Cost / High-Throughput TTS**: `gemini-3.8-flash-lite-tts`
  - **Consent Verification ASR Transcription**: `gemini-3.5-transcribe`
- **API Surfaces**:
  - **Voice Management (`src/voice_replication/client.py`)**:
    - `client.voices.create(store=..., voice={...})` (`store=True` stateful vs `store=False` stateless, or `type="prompted"` Voice Design)
    - `client.voices.list(type_=...)`
    - `client.voices.get(id="voice_...")`
    - `client.voices.delete(id="voice_...")`
  - **Speech Synthesis & Transcription**:
    - `client.interactions.create(model=..., input=[...], response_format={"type": "audio"}, generation_config={"speech_config": ...})` for TTS, and `generation_config={"transcription_config": {"language_codes": [...]}}` for `gemini-3.5-transcribe`.

---

## 4. Domain & Architectural Guardrails (`B1`–`B9`)

All code changes must preserve the 9 tagged binary assertions defined in [`SPEC.md`](SPEC.md) and [`docs/testing.md`](docs/testing.md):

1. **`B1 [det]` — Static Gate & Python 3.13 Typing**: `make check` (`codespell`, `ruff`, `pyright`, `pytest >=85%`) passes with PEP 585/604 typing (`list[...]`, `dict[...]`, `X | None`) across `src/` and `tests/`.
2. **`B2 [arch]` — SDK & Model Compliance (`src/voice_replication/client.py`)**: Uses `google-genai` (`client.voices.*` and `client.interactions.create`) exclusively with `gemini-3.8-flash-tts`, `gemini-3.8-flash-lite-tts`, and `gemini-3.5-transcribe`.
3. **`B3 [arch]` — Consent Gate Enforcement (`src/voice_replication/consent.py`, `src/voice_replication/cli.py`)**: Audio pre-flight (`prep-audio`) transcribes speaker consent audio via `gemini-3.5-transcribe` (`--verify-consent` default) and enforces normalised `SequenceMatcher` similarity `>=0.88` (`DEFAULT_SIMILARITY_THRESHOLD`) against the canonical consent statement.
4. **`B4 [det]` — Audio Format & Duration Bounds (`src/voice_replication/audio.py`)**: Prepared reference and consent clips are normalised to 24,000 Hz, mono, 16-bit PCM WAV (`pcm_s16le`), and reference (`source`) clips are strictly bounded between `10.0s` and `30.0s`.
5. **`B5 [arch]` — Lifecycle & Cross-Repo Config (`src/voice_replication/models.py`, `src/voice_replication/config.py`)**: Registry tracks stateful (`store=True`, 365-day TTL) vs stateless (`store=False`, 7-day TTL) and Voice Design personas, and `VOICE_REP_GEMINI_API_KEY` overrides generic `GEMINI_API_KEY` when invoked outside the repository.
6. **`B6 [arch]` — GCS Security & Cost-Tiered Storage (`src/voice_replication/storage.py`)**: Enforces regional bucket (`europe-west2`), Uniform Bucket-Level Access, enforced Public Access Prevention, `COLDLINE` default storage class for `.wav` clips, and explicit `blob.storage_class = "STANDARD"` override when uploading `voices.json`.
7. **`B7 [mech]` — Dual-Mode Agent-Aware CLI (`src/voice_replication/cli.py`)**: Every CLI command supports `--json` (valid JSON on `stdout`), mutating commands support `--dry-run`, and errors emit actionable hints on `stderr`.
8. **`B8 [security]` — Secret & Biometric Audio Hygiene**: `.gitignore` excludes `.env`, `data/`, `output/`, `*.wav`, `*.mp3`, and `.cache/`; `.gitattributes` configures `git-crypt` (`*.enc`); and tracked configuration (`.env.template`, `src/voice_replication/config.py`) contains zero hardcoded personal GCP project IDs or API keys.
9. **`B9 [docs]` — Documentation & Visual Standards**: Core docs use English (UK) spelling, a blank line after every Markdown heading, relative links only (zero `file:///` URIs), `docs/images/architecture.png` with zero Mermaid/ASCII diagrams, and document all `VOICE_REP_*` env vars and official references.

---

## 5. Security & Public-Repository Hygiene

- **Sanitised `.env.template` & Tracked Files**: Keep personal GCP project IDs, bucket names, voice aliases, and API keys strictly in `.env` (git-ignored) and [`.env.enc`](.env.enc) (`git-crypt` encrypted). Tracked code, [`Makefile`](Makefile), [`.env.template`](.env.template), and documentation must use generic placeholders (`<your-project>`, `<voice-name>-voice-replication`, `<voice-name>`).
- **Shared `git-crypt` Key**: This repository is unlocked using the shared symmetric key at `~/localdev/git-crypt-key`. Always run `git-crypt-helper.sh status` (and `sync-from-enc` if `.env.enc` is newer) before editing `.env`, and run `sync-to-enc .env` before committing secret updates.
- **Makefile Variable Safety**: Never use `NAME ?=` or `LANG ?=` in [`Makefile`](Makefile) (which collide with WSL/Linux `$NAME` and `$LANG`); use `DISPLAY_NAME ?=` and `LANGUAGE ?=`.

---

## 6. Verification & Testing Workflow

Follow the three-tier verification funnel (`Tier 1 -> Tier 1.5 -> Tier 2`) after code or documentation changes:

```bash
# Tier 1: Deterministic mechanical gate ($0 cost)
make check

# Tier 1.5: Verify B1-B9 rubric parsing & target file resolution offline
uv run --offline ~/.gemini/config/skills/tiered-rubric-loop/scripts/eval_rubric.py --dry-run --json

# Tier 1.5: Fast calibrated decision screening via gemini-decision-1 (BypassSandbox: true)
uv run ~/.gemini/config/skills/tiered-rubric-loop/scripts/eval_rubric.py --json
```

`make check` executes:

```bash
uv run codespell -s
uv run ruff check --fix .
uv run pyright
uv run pytest -m "not live" --cov=voice_replication --cov-report=term-missing
```

Once Tier 1 and Tier 1.5 are green on multi-file slices or PRs, run **one** fresh stateless `research` Critic pass (`Tier 2`) on escalated items and `[arch]` / `[security]` assertions (`B2`, `B3`, `B5`, `B6`, `B8`) before completing the loop.

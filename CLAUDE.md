# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A set of Agent Skills (not an app) for comparing Japanese and Chinese statutes article by article. Each directory under `skills/` is a self-contained skill (`SKILL.md` + `scripts/` + `references/` + `tests/`). Docs are in Japanese; replies and reports follow the language the user asks in (`report_language`, fixed report strings in `skills/jcl-compare/references/report_labels.json`).

The same `skills/` is shipped to several agents through manifests at the repo root; keep `name`/`version`/`description` in sync (tested in `test_jcl_compare.py`, class `Packaging`):

| Manifest | Read by |
|---|---|
| `.claude-plugin/plugin.json` (version source of truth) | Claude Code, claude.ai (`.plugin` upload) |
| `.claude-plugin/marketplace.json` | Claude Code and Codex marketplaces (one entry, `url` source = this repo) |
| `plugin.json` (Agent Plugins 1.0, `additionalProperties: false`) | Codex, Cursor |
| `gemini-extension.json` | Gemini CLI |

Other agents install the skills with `npx skills add`. Keep SKILL.md agent-neutral: agent-specific instructions (e.g. network allowlisting) go in short per-agent bullets.

Pipeline: **fetch → normalize → align → write comparison JSON → verify → report**

| Skill | Role | Source |
|---|---|---|
| `skills/jcl-fetch-jp/` | Fetch JP law (`scripts/fetch_articles.py`, plus upstream bash/curl scripts) | e-Gov法令API v2 (`laws.e-gov.go.jp`) |
| `skills/jcl-fetch-cn/` | Fetch CN law (`scripts/flk.py`) | 国家法律法规数据库 (`flk.npc.gov.cn`, undocumented JSON API + official DOCX) |
| `skills/jcl-compare/` | normalize / align / embed / verify / report | outputs of the two above |
| `skills/jcl-cite-check/` | Check statute citations in a user's document against fetched text (`scripts/cite.py extract/check`) | the document + fetcher outputs |
| `skills/jcl-cite-list/` | Formatted list / table / appendix of the provisions a document cites (`../jcl-cite-check/scripts/cite.py list`; no scripts of its own) | same |

The contract between fetchers and the comparer is **`jcl-law/0.1`** (one law = one JSON file), specified in `skills/jcl-compare/references/jcl-law-0.1.md`. Comparison output is `jcl-comparison/0.2` (`skills/jcl-compare/references/comparison-schema.md`): each side may be a law set (several laws; one-to-many / many-to-many), and 0.1 files (one law per side) are still read. The agent never adds a law to a set on its own: `lawset.py cited` + law-list searches + official-DB full-text searches (`lawset.py hits`, which reads saved fetcher output and stays offline) feed an omission check that is shown to the user. `lawset.py hits --comparison` also adds `absences[].db_search`, so "no provision" claims show the statutes outside the set that contain the term (V7 warning). If you change a fetcher's output or the comparer's input handling, keep both sides consistent with the spec; readers must ignore unknown fields.

## Commands

All scripts are Python 3.10+ stdlib only (fetchers 3.9+). Embeddings optionally need `pip install fastembed` (or sentence-transformers); tests don't.

```sh
# jcl-compare (run from repo root; uses tests/fixtures/env-law/ and tests/fixtures/labor/)
python3 -m unittest skills/jcl-compare/tests/test_jcl_compare.py
python3 -m unittest skills/jcl-compare/tests/test_jcl_compare.py -k test_align_runs   # single test

# jcl-fetch-cn (plain asserts, no unittest)
cd skills/jcl-fetch-cn && python3 tests/test_parse.py

# jcl-cite-check / jcl-cite-list (cite.py imports jcl_common from jcl-compare/scripts)
python3 -m unittest discover -s skills/jcl-cite-check/tests -p 'test_*.py'

# jcl-fetch-jp
cd skills/jcl-fetch-jp && python3 -m unittest discover -s tests -p 'test_*.py'
cd skills/jcl-fetch-jp && bash tests/test-law-text.sh && bash tests/test-source-url.sh
```

All tests are offline (fixtures / synthetic data). Typical jcl-compare run (from `skills/jcl-compare/`):

```sh
python3 scripts/normalize.py RAW.json -o work/jp.json
python3 scripts/embed.py --check                                             # embeddings usable now? (no install/download; exit 1 = use bundle.py)
python3 scripts/embed.py work/jp.json work/cn.json --out-dir work/emb        # optional
# flow A (embeddings): every JP article x every CN article, no map; --md-dir splits tables per JP law
python3 scripts/align.py work/jp.json work/cn.json --chapter-cn 总则 \
    --embeddings work/emb/jp.*.emb.json work/emb/cn.*.emb.json -o work/cand.json --md-dir work/cand
# flow B (no embeddings): a model reads bundles narrowed by a law map (sub-agents or the agent itself)
python3 scripts/bundle.py outline work/jp.json work/cn.json -o work/outline.md   # chapters -> agent writes work/map.json
python3 scripts/bundle.py make work/jp.json work/cn.json --map work/map.json --out-dir work/bundles   # token estimate, unmapped CN chapters, rescue bound; ask user first
python3 scripts/bundle.py merge work/bundles --reader subagent -o work/cand.json --md work/cand.md
python3 scripts/bundle.py rescue work/bundles --candidates work/cand.json --out-dir work/rescue   # weak JP articles vs CN outside the map
python3 scripts/bundle.py merge work/rescue -o work/cand.json
python3 scripts/assemble.py work/parts -o work/comparison.json   # agent writes comparison JSON in parts
python3 scripts/verify.py work/comparison.json     # -> comparison.verified.json; fix until 0 errors
python3 scripts/report.py work/comparison.verified.json -o work/report.md
python3 scripts/evaluate.py                        # scores align.py against references/gold/ (--candidates GOLD CAND for any candidates file)
```

## Architecture notes

- **Fetchers keep source text verbatim** (only e-Gov ruby readings dropped). All comparison-oriented normalization (ids, plain text, hashes, 簡体字↔日本字体 unification via `kanji_map.py`) belongs in `jcl-compare/scripts/normalize.py`, not in the fetchers. Shared helpers (numerals, label→num, `load_law`, schema constants) live in `jcl_common.py`.
- **Article numbering**: `num` is Arabic; JP 枝番 `14の2` → `14-2`, CN `第X条之一` → `X-1`, bulk-deleted ranges `30:31`. CN 款 corresponds to JP 項 (not 款).
- **Candidates come from one of two separate flows, never from field-specific dictionaries** (removed: they only worked for environmental law). Flow A: `align.py --embeddings` compares every article with every article (semantic similarity + a little kanji overlap, weights tuned by `evaluate.py`, results in `references/evaluation.md`); it never narrows with a law map (`--map` is refused) and drafts `law_map` from where the top candidates fall (`chapter_map`, `law_map_draft`). Flow B: a model (lightweight sub-agents, or the agent itself) judges `bundle.py` bundles narrowed by a law map; `make` warns about CN chapters the map leaves out (left out on purpose: `{"jp": [], "cn": [...], "note": ...}`) and `rescue` re-checks weak JP articles against the openings of CN articles outside their pool. Flow B must show the user `make`'s token estimate, unmapped chapters and rescue upper bound and get a go-ahead first. The flows are not mixed; `candidate_search` in the comparison JSON records which one ran (V15). They are candidates only: the agent decides correspondences after reading articles with `lawtool.py`.
- **`verify.py` is the guardrail**: quotes must exist verbatim in the source, articles must exist, "stricter/looser" claims need a stated basis, "no provision" claims are checked against `absences` search terms, non-current laws and per-approach requirements (`references/approaches.json`) are enforced, false friends (`false_friends.json`) produce warnings, confidence < 0.9 → 要確認. `examples/kihon_x_code/` must keep verifying (tested).
- **Citation skills** (`jcl-cite-check`, `jcl-cite-list`) work on the user's own document, not on a comparison. `cite.py extract` reads .md/.txt/.docx (with footnotes)/.pptx with stdlib only and writes `jcl-citations/0.1`; it is heuristic (law name = text before 第N条 ending in 法/法典/条例…, 同法/同条, aliases the document defines, a bare 第N条 inherits the previous law of the paragraph), so SKILL.md lets the agent fix `cites.json` by hand. `check` needs whole-law fetches (`--all`), otherwise unfetched articles look missing. Both are plain Agent Skills, so they show up as slash commands without agent-specific frontmatter (`/jcl:jcl-cite-check` in Claude Code).
- **jcl-fetch-jp** fetches the whole law once via `/law_data/{law_id}` and slices locally, because `elm`-scoped fetches lose the chapter `path`. Exit codes are meaningful (`2` = ambiguous name → candidates on stdout, `3` = some articles missing); same pattern in `flk.py` (`2` choose, `3` not found, `4` article missing).
- **jcl-fetch-cn**: article text is never in the API — it parses the DOCX. Version selection prefers 有效 → 尚未生效 → 已修改 → 已废止. Many CN environmental laws were repealed by 生态环境法典 (effective 2026-08-15, Art. 1242); use `flk.py successor` and the 法典 for comparisons. The API is undocumented and may change; confirmed vs. guessed facts are listed in its SKILL.md.

## Development loop

Humans decide two things: what to build (an approved plan) and whether it ships (merge). Agents run everything in between.

- **Plans**: multi-step work starts from a plan in `docs/superpowers/plans/` (gitignored). Only work on a plan that has a `**承認:**` line; never add that line yourself.
- **Done** = all five test commands above pass. A Stop/SubagentStop hook (`.claude/hooks/stop-tests.sh`) runs them whenever `skills/` has uncommitted changes and sends you back on failure; after 3 consecutive failures it lets you stop — report the failure instead of weakening tests.
- **Branches**: work on `agent/<plan-name>`, commit per task, never push, merge, release or publish without being asked.
- **Review**: before reporting a task done, have a separate agent review the diff and fix or explain each finding.
- **Install docs**: install commands shown to users (README「はじめての方へ」/quick start, `docs/getting-started.*`, `trial/handout.*`, `trial/INSTALL.md`) are registered in `docs/install-commands.json`; the `InstallDocs` tests keep the docs and that file identical. `.github/workflows/install-watch.yml` runs `docs/check_install.py` weekly against the official pages (commands and facts such as required plans) and link targets, and opens an Issue on drift. When changing an install step, edit the JSON and every listed doc together.
- **Recurring**: `/loop /next-task` advances an approved plan one task per iteration; `/loop 12h /api-watch` checks that the live e-Gov and flk APIs still fetch and parse (the flk API is undocumented).

## Conventions

- Domain rules in `skills/jcl-compare/SKILL.md` ("守ること") are enforced by `verify.py`/`report.py`: never assert anything not in the source text, label translations of quotes (the side whose language differs from `report_language`) as unofficial reference translations (参考訳(非公式) in Japanese reports), state versions/dates/sources.
- Licensing: repo is GPLv3; `skills/jcl-fetch-jp/` is an MIT fork of HighBridgeDragon/jp-law-skill — keep its `LICENSE` and `NOTICE.md` intact.
- The repo will be published as-is. Dev-only files are gitignored: caches/outputs (`out/`, `cache/`, `work/`, `*.emb.json`) and `.claude/` (its `skills/` holds symlinks to `skills/*` so the in-development skills load in this project). Fixed test data goes in `tests/fixtures/`.

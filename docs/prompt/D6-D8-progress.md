# D6 / D8 进度（每个 commit 后 append）

## D6 — constraints 前置
- commit: (filled at commit time)
- files: core/model.py, contract/parser.py, assemble_impl/produce.py,
  tests/test_d6_constraints_front.py, tests/test_d5_prompt_sections.py,
  docs/prompt/constraints-example.md
- red: test_d6 4 failed (no renderer/section)
- green: 7 passed (D6 + D5)
- reverse: move `<constraints>` after `</engine>` => position test red
- full: 1837 passed
- notes: `constraints.checklist[]` (rule/example/counter); missing example => ContractParseError;
  empty checklist => no `<constraints>` bytes.

## D8a — read / grep（身份解析地基）
- commit: (filled at commit time)
- files: core/ports.py, services/registry.py, tests/test_d8a_read_grep.py
- red: 3 failed (missing read/grep handlers)
- green: 6 passed
- reverse: remove `read` from menu => alias/menu test red
- full: 1843 passed
- notes: identity file:<path>/source:<ref>/upstream:<id>; read window + next_offset;
  grep path:line + context + remaining; old names dispatch unchanged.

## D8b — write / edit / run / check / describe / semantics
- commit: (filled at commit time)
- files: core/ports.py, services/registry.py, tests/test_d8b_six_entries.py
- red: 3 failed (missing entries/dispatch)
- green: 5 passed
- reverse: remove `write` from menu => menu test red
- full: 1848 passed
- notes: check(level=local|provenance|dryrun), describe(what=subtask|contract|inputs),
  semantics(term / field:<x> / check:<usage>); old names still dispatch.

## D8c — BLOCKED (menu switch reverted, not committed)
- tried: menu = 8 names, old names alias-only (servable_specs keeps them)
- readings: menu 8, desc 738 chars (<=2000)
- REVERSE FAILURE COUNT: 54 existing tests red (> 20 stop line)
- categories: test_acceptance 9, test_volume_prompt 7, test_tool_face 7,
  test_services 4, test_tool_contract_scope 3, test_readings 3,
  test_d2_empty_write_scope 3, then 2/1 each in runner/review/plan_input/
  command_guard/write_target/traces/reflection/patch_edits/model/files_read/
  d7/d3/cli/check_first
- action: reverted the menu filter; tree green again at 1848 passed
- next: decide whether to migrate the 54 tests (mechanical, mostly old-name
  menu/message assertions) or gate the short menu behind an env flag

## D8c — 分类表已交，迁移停线
- table: docs/prompt/D8c-classification.md (54 rows: ①28 / ②25 / ③1)
- P0 prerequisite found: tool_families() must map short-menu verbs back to
  files/sources/shell/check/semantics/task families; without it instruction and
  discipline gating silently drops sections.
- attempt: short menu + family mapping => 121 red (>20 stop line), reverted.
  Root cause of the extra 67: family mapping changes which prompt/instruction
  sections render for read/write blocks; tests pin those sections' old names.
- no skip/xfail; no assertion weakened; tree back to 1848 passed.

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

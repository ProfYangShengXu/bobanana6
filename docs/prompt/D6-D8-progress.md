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

## D8c 批一 — P0（族映射 + 开关 + 短名渲染 + 门镜像）+ 形状类迁移
- files: `core/ports.py`, `services/tools.py`, `assemble_impl/produce.py`,
  `tests/test_d8c_menu.py`（新）, 以及 12 个形状测试文件
- P0 落点：
  - `produce.py::_VERB_FAMILIES` / `tool_families()`：8 个动词显式映回族名；
    `read`/`grep` 按能力（sources → traces → task → files）定族
  - `core/ports.py::ToolSet.tool_menu` + `specs()` 过滤：`BB6_TOOL_MENU=short|legacy`，本批默认 legacy
  - `produce.py::render_tool_names()`：短菜单下提示词统一改说 8 个短名
  - `core/ports.py::_advertises()`：`edit` 与 `files.patch` 同走轮内动态门；
    空写区隐藏 `write`/`edit`，`read`/`grep` 只在没有别的可读通道时隐藏
- 菜单读数：legacy = 27（旧 19 + 新 8），short = 8
- 迁移读数：**删 1 / 迁 23 / 增 10 / 全量 1857 passed**（legacy 默认）
  - A：删 `test_the_readback_rule_names_files_read`，新增 `test_the_readback_rule_names_read`
  - B：只换名字/断言目标，判据强度逐字保持
  - C：`test_d7` 两条把 L0 契约的扣除改成按实际菜单口径（阈值 250 / 3200 不动）
- short 模式剩余红测：21 条（20 条端到端行为 + `test_traces`），留给批二
- 「76 条零改动转绿」证据：`BB6_TOOL_MENU=short` 下这 76 条 **76 passed**（一条未改）
- 反向：4 条新钉子各破坏一次实现 ⇒ 各自 1 failed（族映射 / 短名渲染 / edit 门 / 空写区门）

### 空断言扫描（`not in` / `assert not any`，按短菜单口径）
| 位置 | 断言 | 为什么空转 | 建议 |
|---|---|---|---|
| `test_tool_face.py:71,79,87,93,135,198,217,246` | `"files.patch" not in specs` | 短菜单 `specs()` 只有短名，旧名永不出现 | 换 `edit`（或按 `tool_menu` 取对应名） |
| `test_command_guard.py:229` | `"files.patch" not in _names` | 同上 | 同上 |
| `test_model.py:145` | `"sources.snapshot" not in specs` | 同上 | 换 `read` |
| `test_tool_contract_scope.py:112` | `"sources.read" not in names` | 同上 | 改成断言 `read` 的描述里没有 `src-1`（保住“不编造授权清单”） |
| `test_d3_tool_preconditions.py:20,21,42` | `"task.upstream*" not in names` | 短菜单没有带点旧名；门已移到 `describe(what="inputs")` 的返回内容 | 批二改成行为断言（无 inputs 时 `inputs` 为空） |
| `test_formalism_menu.py:67,68` | `"semantics.lookup" not in system` | 短名渲染后旧名永不出现在提示里 | 换 `"semantics" not in system` |
| `test_tool_face.py:203` | `"traces.read" not in opened` | 短菜单无 `traces.*`；`read` 又因来源而在场 | 批二改成能力断言（T-01 取不到上游轨迹） |
| `test_volume_prompt.py:158` | `"files.read" / "sources.read" not in section` | 短名渲染后旧名永不出现 | 已有正向 `read` 断言兜底，可删旧名半边 |

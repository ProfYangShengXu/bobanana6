# bb6 改动文档 v1：契约作者 + 单块能力

> 依据：`../bb6-改动规格-v1.md`（下称"规格"）。
> 核对 revision：`bobanana6` @ `5f7b74badf23b0b47ad6c94a61842782e4e3f4ac`（2026-10-27）。
> 核对对象二：`/root/bb6harbor/bb6_agent.py`，526 行，md5 `c903f4eff79b342e4d4044f29b6eafb4`（2026-10-23）。
> 核对方式：每条 `file:line` 都用 `nl -ba <file> | sed -n 'A,Bp'` 与 `grep -n` 在当前树上复核；
> 下面"实际"列的代码是逐字摘录，不是转述。
> 本文只写「改什么 / 改在哪 / 怎么判」，不改代码。

---

## 0. 边界：`bb6harbor/bb6_agent.py` 不在本仓库

规格 §1 的前 6 条全部指向 `bb6harbor/bb6_agent.py`，**这个文件不在 `bobanana6` 仓库里**：

```text
$ cd /mnt/c/Users/45140/OneDrive/Desktop/项目/bobanana6
$ find . -name bb6_agent.py -not -path './旧版本/*'          # 0 命中
$ ls /root/bb6harbor/
bb6_agent.py  bb6_agent.py.bak  pick_easy.py  tb2harbor.py
```

它是 **harbor 侧适配器**（`class Bb6Agent(BaseAgent)`），工作方式是把本仓库的
`src/` 上传到容器 `/opt/bb6/src`，再在容器里跑 `python3 -m bobanana6.cli run`
（`bb6_agent.py:32-34`、`:199-203`、`:282-295`）。

**这条边界决定的落点规则：**

| 改动 | 能不能落本仓库 | 落在哪 |
|---|---|---|
| A1 规则 2（交付物名必须相对） | 能（契约入口）＋必须（适配器侧归一） | `contract/parser.py` 拒绝 + `bb6_agent.py` 归一（仓库外） |
| A2 `scripts/dump_plan.py` | 能（新增脚本） | 本仓库根 `scripts/` |
| B 工具面 13→5 | 能（工具面在本仓库 `core/ports.py`） | 本仓库 |
| C plan.json / patch | 能（`SplitPlan` 在本仓库） | 本仓库 |
| D fewshot 库 | 能（纯数据 + 测试） | 本仓库 |
| 适配器侧所有"在写 yaml 之前"的动作 | **不能** | `/root/bb6harbor/bb6_agent.py`，本仓库测不到 |

> 结论先行：规格里凡写"`bb6_agent.py` 在写 yaml 之前……"的，都需要在 `/root/bb6harbor` 单独交付与验收；
> 为了保证"改错能被测试抓住"，本仓库应同时把**同一不变量**落在契约入口（`contract/parser.py`），
> 由本仓库的 1650 条测试守着。两边是同一规则的**双落点**，不是两套规则。

---

## 1. 规格 file:line 逐条核对

规格把路径写成 `src/.../services/workspace.py`；实际路径是 `src/bobanana6/services/workspace.py`。
下面 10 条按规格顺序核对。

### 1.1 `bb6harbor/bb6_agent.py:238` —— 部分不符

- **规格原文**：单 agent 模式曾把交付物名换成 `.bb6_done`（已修）。
- **实际**（`/root/bb6harbor/bb6_agent.py:237-244`）：
  ```python
  if not dels:
      dels = [{"name": ".bb6_done", "desc": "完成标记"}]
  # ★ 单 agent 模式：只把【块数】压成 1，绝不改交付物名。
  #   ★★ 曾经这里写的是 dels = [{"name": ".bb6_done", ...}]，
  ```
- **判定**：规格原文写的是"`dels = [{"name": ".bb6_done"}]` 已修"，实际 `:238` **仍然在**，
  只是从"单 agent 改名"退成了"翻译器一个交付物都没产出时的兜底"。真正被修掉的是
  `:245-251` 的单 agent 压块（现在只 `dels[:1]`，不改名）。**这一行不是"已删除"，不能按"已修"验收。**
  兜底名 `.bb6_done` 本身也违反 A1 规则 1（`target` 必须等于某个 `deliverables[i].name`），
  且会与真实断言目标对不上（v31 的 0 分现场）。

### 1.2 `bb6harbor/bb6_agent.py:251` —— 相符

- **实际**：`dels = dels[:1]`
- **判定**：与规格"现在的修法是 `dels = dels[:1]`，只压块数不改名"逐字相符。

### 1.3 `bb6harbor/bb6_agent.py:444` —— 行号相符，文本不符

- **规格原文**：`target = json.dumps(dels[0]["name"])   ← 派生已有`
- **实际**：`target = json.dumps(dels[0]["name"] if dels else ".bb6_done")`
- **判定**：规格原文写的是 `json.dumps(dels[0]["name"])`，实际在 `:444` 且**多一个 `.bb6_done` 兜底**。
  "派生已有"成立；但 `dels` 为空时 `target` 会退化成 `.bb6_done`，此时它既不等于任何
  `deliverables[i].name`，也与 `:238` 的兜底交付物形成"两个常量各写一遍"——正是规则 1、3 要防的形态。

### 1.4 `bb6harbor/bb6_agent.py:350` —— 相符

- **实际**：`async def _filter_dead(...)`，docstring 首行 `★ 负向过滤：在**未修复的初始状态**下跑一遍，一开始就通过的断言直接丢掉。`
- **判定**：与规格"断言负向过滤（未修复状态下先跑一遍）"相符。

### 1.5 `bb6harbor/bb6_agent.py:476` —— 行号偏 14

- **规格原文**：goal 里塞了一段"用 shell.run 干活 / 别传 workdir"。
- **实际**：`:474-481` 是 `notes_lines` 列表；`:476` 是 `f"★ 工作目录 {opts.workspace or '/app'}，用 shell.run 干活。"`；
  "别传 workdir"在 **`:490`**（`★ 调 shell_run 时【不要传 workdir】…`），整个 goal 块在 `:483-494`。
- **判定**：规格原文写的是 `:476`，实际这段指令跨 `:474-494`，其中"别传 workdir"在 `:490`。
  另外这里写的是 `shell.run`（点号）而 `:487`/`:490`/`:492` 写的是 `shell_run`/`files_write`（下划线）——
  这不是笔误：模型看到的是**线格式**（`adapters/tool_names.py:64-69` 的 `wire_name()` 把 `shell.run → shell_run`），
  内部名是点号。文档里引用工具名时必须说清是哪一层。

### 1.6 `bb6harbor/bb6_agent.py:526` —— 相符

- **实际**：`wc -l == 526`；文件里没有"产出 yaml 后、开跑前把 plan 读回来自检"的任何代码。
  唯一的回读是 `:271-273` 的 **YAML 合法性**回读（`yaml.safe_load` → `YAML_OK`）。
- **判定**：与规格"全文 526 行，没有编译期回读"相符。但要区分：
  **YAML 合法性回读 ≠ plan 回读**——前者只证明 YAML 没撑破，不证明块数/接线/写块存在。

### 1.7 `src/bobanana6/services/workspace.py:641` —— 相符

- **实际**（`:636-642`）：
  ```python
  # ★★ `"."` / `"./"` 是「就在工作区根」的意思，等价于不传 workdir。
  if isinstance(workdir, str) and workdir.strip().replace("\\", "/") in (".", "./"):
      workdir = ""
  ```
- **判定**：与规格"workdir '.' → '' 的归一（已修，不是卡点）"相符。归一后 `workdir` 为空，
  不再进 `_inside()` 的 `relative_parts()`。

### 1.8 `src/bobanana6/services/workspace.py:268` —— 相符

- **实际**：`reject_redundant_prefix: bool = True  # blame: fail-closed …`
- **判定**：与规格"`reject_redundant_prefix` 默认 True（fail-closed）"相符。

### 1.9 `src/bobanana6/services/registry.py:676` —— 行号偏 6

- **规格原文**：`shell_run` 的 workdir 进 `relative_parts()`。
- **实际**：`:676` 是 `try:`；`workdir` 在 **`:682`** 读取：
  ```python
  workdir=str(args.get("workdir", "")),
  ```
  之后经 `workspace.run()` → `workspace.py:641` 归一 → `:643-646` 重复前缀拒 → `:649 _inside()`
  → `workspace.py:289` 才真正 `relative_parts(path)`。
- **判定**：规格原文写的是 `registry.py:676`，实际读取在 `:682`（偏 6 行），
  且"进 `relative_parts()`"发生在 `workspace.py:289`（不是 registry）。**按代码为准：`registry.py:682` + `workspace.py:641/289`。**

### 1.10 `src/bobanana6/decompose/strategies.py:425` —— 行号偏 3

- **规格原文**：一个交付物一个写块 ⇒ 终端任务永远 `blocks=['T-01']`。
- **实际**：`:425` 是 `split_single()` 的 docstring
  `"""No fan-out: one write block per deliverable, all at the same layer (star)."""`；
  真正的循环在 **`:428-433`**：`for index, deliverable in enumerate(contract.deliverables, start=1)` → `id=f"T-{index:02d}"`。
- **判定**：规格原文写的是 `:425`，实际"一个交付物一个写块"在 `:428-433`。语义成立
  （单交付物终端任务 ⇒ 唯一写块 `T-01`，`shape="star"`）。

### 1.11 规格的隐含前提核对：`13` 与工具名

规格 B 说"工具面收敛 13 → 5"，保留 `shell_run / files_read / files_write / sources_read / finish`。
在当前树上实测（可复现）：

```bash
PYTHONPATH=src:. python - <<'PY'
from bobanana6.core.ports import ToolSet
from tests.fakes import FakeSemantics, FakeTask, FakeCheck, mini_ontology
ts = ToolSet(subtask="T-01", semantics=FakeSemantics(mini_ontology()), task=FakeTask(()),
             check=FakeCheck(), sources=object(), workspace=object(), has_deliverable=True)
print(len(ts.specs()), [s.name for s in ts.specs()])
print(len(ts.servable_specs()))
PY
# => 13 ['task.mysubtask','task.upstream','task.upstream_all','task.contract',
#        'check.local','check.provenance','check.assemble_dryrun',
#        'sources.snapshot','sources.read','sources.grep',
#        'files.read','files.write','shell.run']
# => 14   （多出来的是 files.patch：写过文件之后才亮，ports.py:762-764）
```

- **"13" 的含义成立**：它是**单块起始可见面**（`ToolSet.specs()`，`ports.py:766-772`），
  与规格数字吻合；但它不是"全部可服务工具"——`servable_specs()` 是 14
  （`ports.py:774-782`），基表 `_BASE_TOOL_SPECS` 是 19 条（`ports.py:552-674`）。
- **工具名要按层读**：规格写的 `shell_run/files_read/files_write/sources_read` 是**线格式名**
  （模型实际看到的）；仓库内部名是 `shell.run/files.read/files.write/sources.read`，
  转换在 `adapters/tool_names.py:64-69`（`wire_name()`）。两种名字都能验收，但不能混用。
- **`finish` 不存在**：`grep -rn '"finish"\|'"'"'finish'"'"'' src tests` = 0 命中；
  仓库里没有名为 `finish` 的工具，收尾是**文本阶段**（`agentloop/loop.py:600` 的 `Phase.TEXT_FINISH`）。
  ⟹ 规格"保留 5 个"实际只有 **4 个对应物**。这条必须改规格或在 B 里显式引入 `finish` 工具，二选一。

---

## 2. 改动 A：契约编译期校验

### A1 target 不变量

**改什么**

- 规则 1（`target` 必须等于某个 `deliverables[i].name`）：**半已有**。
  `bb6_agent.py:444` 从 `dels[0]["name"]` 派生，`:455`（自定义判据）与 `:467`（降级判据）确实共用
  同一个 `target` 变量（规则 3 成立）。要改的是 `:444` 的 `.bb6_done` 兜底：先归一 `dels`，
  再由唯一的 `dels[0]["name"]` 派生；`dels` 为空时**报错退出**，不要造一个假交付物。
- 规则 2（必须是工作区相对路径）：**完全缺失**。
  - 契约入口只查"非空字符串"：`src/bobanana6/contract/parser.py:307-308`
    （`deliverable name must be a non-empty string`）；
    `DeliverableSpec.__post_init__`（`src/bobanana6/core/model.py:508-515`）也不查相对性。
    ⟹ `"/app/summary.csv"` 今天能一路进到切分/写盘，最后在 `workspace.py` 的
    `must be relative to the workspace` 上炸掉（v33 的 10 次 `WorkspaceError`）。
  - 适配器侧也没有归一：`bb6_agent.py:418` 只做 `d.get("name")` 非空过滤。
- 规则 3：**已成立**，不要动。

**改在哪**

- 本仓库（可测）：`src/bobanana6/contract/parser.py:307-308`，在"非空"之后加
  "相对路径"判定（拒绝绝对路径、拒绝 `..` 逃逸）；错误信息带 `$.deliverables[i].name`。
- 仓库外（必须）：`/root/bb6harbor/bb6_agent.py:251-252` 之后、`:266` 调 `_contract` 之前，
  对 `dels` 做一次归一：剥掉 `/app` 前缀、拒绝任何仍以 `/` 开头的名字；
  `:499`（写 `deliverables`）与 `:444`（派生 `target`）都用归一后的同一个名字。
- 建议把归一写成无 harbor 依赖的纯函数（例如 `/root/bb6harbor/names.py`），
  `bb6_agent.py` import 它——否则 `bb6_agent.py` 顶部 `from harbor.agents.base import ...`（`:26-30`）
  会让单测必须先有 harbor，纯函数测不了。

**验收怎么判（机器判定）**

```bash
# 1) 契约入口必须拒（新增测试；改前红、改后绿）
pytest tests/test_contract_parser.py -q -k "absolute_deliverable or relative_deliverable"
#   新增节点：tests/test_contract_parser.py::test_an_absolute_deliverable_name_is_refused
#             tests/test_contract_parser.py::test_a_deliverable_name_escaping_with_dotdot_is_refused
# 2) 既有契约不许被误伤（回归）
pytest tests/test_contract_parser.py tests/test_split.py tests/test_decompose.py -q   # 全绿
# 3) 适配器侧纯函数（仓库外）
python -c "from names import normalize_deliverables as n; assert n([{'name':'/app/s.x'}]) == [{'name':'s.x'}]; print('OK')"
# 期望：打印 OK；若拒绝而非归一，则断言对应错误类型（两种都算通过，但实现只选一种）
```

### A2 编译期回读（最关键的一条）

**改什么**

- 新增 `scripts/dump_plan.py <task.yaml>`：秒级、不联网、不调模型，把 `task.yaml` 编译成 plan 后
  输出 JSON（块数、每块 `id/mode/inputs/output/reads`、策略名、`shape/decision`），并做三条自检：
  1. 块数 > 0 且存在写块；
  2. 每个读块的 `reads` 非空；
  3. 写块 `inputs` 覆盖全部读块的 part 输出。
  任一不满足 → 非零退出（建议 2/3/4），并打印违反项；**不自检就不许开跑**。

**改在哪**

- 新增 `scripts/dump_plan.py`（仓库根**没有** `scripts/` 目录，`ls -d scripts` → No such file，
  所以是"新建目录 + 新文件"）。
- 复用现成入口：`contract.parse_contract_file`（`src/bobanana6/contract/__init__.py:1-20`）
  + `Decomposer.split`（`src/bobanana6/decompose/strategies.py:1066-1068`），
  与 CLI 的装配方式一致（`src/bobanana6/cli.py:183-187`、`assemble_impl/runner.py:320`）。
- 三条自检里能复用的判据：
  - 块数 > 0：`src/bobanana6/core/split.py:153-156`（`empty_plan`，"a plan with no blocks cannot be shipped"）；
  - 写块覆盖 part 输出：`src/bobanana6/core/split.py:272-281`（`no_orphan`：产出既不是交付物、
    也没被任何块消费 → 报"neither delivered nor consumed"）已经能抓住"读块产出了 part 但没人吃"；
  - 读块 `reads` 非空、与"写块存在"：**没有现成判据**，A2 自检里新加
    （`split.py` 的 `CHECKS`/`STRUCTURAL_CHECKS` 清单在 `:32-51`，没有这两条）。
- 注意形状：`split_single` 返回 `shape="star"`（`strategies.py:425`），而 `layer_wiring` 只在
  `shape=="layered"` 时跑（`split.py:191`）——所以 A2 的"接线"自检不能只靠 `layer_wiring`，
  对 bb6 的终端任务要用 `no_orphan` + 自检第 3 条兜住。

**验收怎么判（机器判定）**

```bash
# 1) 正常契约：0 退出 + JSON 自检
python scripts/dump_plan.py examples/task.yaml --ontology examples/ontology.yaml --json > /tmp/plan.json
echo $?                                    # 期望 0
python - <<'PY'
import json
p = json.load(open("/tmp/plan.json"))
blocks = p["blocks"]
assert len(blocks) > 0, "empty plan"
assert any(b["mode"] == "write" for b in blocks), "no write block"
reads = [b for b in blocks if b["mode"] == "read"]
assert all(b.get("reads") for b in reads), "read block with empty reads"
# 字段名以 dump_plan 的 schema 为准；这里按每块单值 "output" 给示例
produced = {b["output"] for b in reads}
consumed = {i for b in blocks if b["mode"] == "write" for i in b["inputs"]}
assert produced <= consumed, f"unwired parts: {produced - consumed}"
print("PLAN_OK", len(blocks))
PY
# 期望：PLAN_OK >=1
# 2) 负向：0 块 → 非零退出
python scripts/dump_plan.py <一个删光 blocks 的 yaml> ; echo $?    # 期望 != 0
# 3) 负向：删掉唯一写块 → 非零退出
#    （构造只含读块的 plan，期望自检第 1 条报 "no write block"）
```

### A3 四条负向测试

| 规格的负向测试 | 现状 | 位置 | 验收（机器判定） |
|---|---|---|---|
| `target` 与交付物不同名 → 必须拒绝 | **已有** | `core/consist.py:150-153`（`orphan_target`）、`:387`；`tests/test_consist.py:114` | `pytest tests/test_consist.py::test_orphan_target -q` |
| 交付物名 `/app/summary.csv` → 必须归一或拒绝 | **缺**（见 A1 规则 2） | 新增：`contract/parser.py:307-308` | `pytest tests/test_contract_parser.py -q -k absolute_deliverable`（改前红） |
| 删掉唯一写块 → 必须拒绝 | **半缺**：`empty_plan` 只拦"0 块"（`split.py:153-156`）；"有读块、没写块"今天不在 split 期拒，要等到装配期 `cut_complete`（`core/assemble.py:129`，"deliverable … is produced by no block"） | 建议在 `split.py` 新增一条结构检查（如 `no_writer`），或在 A2 的自检里拒 | `pytest tests/test_split.py -q -k "empty_plan or no_writer"`；新节点 `test_a_plan_with_reads_but_no_write_block_is_rejected` |
| `dump_plan` 返回 0 块 → 必须拒绝 | **缺**（脚本不存在） | 新增 `scripts/dump_plan.py`（A2） | `python scripts/dump_plan.py <0 块 yaml>; test $? -ne 0` |

> 规格"不绿不许放开 C"：这四条里 1 条已有、1 条要新增在 parser、1 条要新增在 split、1 条随 A2 脚本新增。
> 落地顺序建议：parser（A1）→ split 新检查（A3-3）→ dump_plan（A2）→ 一起跑四条。

---

## 3. 改动 B：工具面收敛 13 → 5

### B1 保留 / 挪走

**现状（实测，不是估算）**

- 基表 19 条：`src/bobanana6/core/ports.py:552-674`。
- 单块起始可见 13 条：`ports.py:766-772`（`specs()`，受 `_advertises` 能力门约束，`:744-764`）。
- 注册面 14 条：`ports.py:774-782`（`servable_specs()`，`files.patch` 的"写后亮"门在 `:762-764`）。
- 注册表 catalog 与 `TOOL_NAMES`：`services/registry.py:733-755`（catalog）、`:79-105`（`TOOL_NAMES`）。

**规格的 13 个名字 → 仓库对应物**

| 规格（线格式） | 仓库内部名 | 去留 |
|---|---|---|
| `shell_run` | `shell.run` | 保留（`ports.py:649-657`） |
| `files_read` | `files.read` | 保留（`ports.py:600-608`） |
| `files_write` | `files.write` | 保留（`ports.py:612-620`） |
| `sources_read` | `sources.read` | 保留（`ports.py:578-586`） |
| `finish` | **不存在** | **无对应物**（收尾走 `loop.py:600` 的文本阶段） |
| `task_contract` | `task.contract` | 挪走 |
| `task_mysubtask` | `task.mysubtask` | 挪走 |
| `task_upstream` / `task_upstream_all` | `task.upstream` / `task.upstream_all` | 挪走 |
| `check_local` / `check_provenance` / `check_assemble_dryrun` | `check.local` / `check.provenance` / `check.assemble_dryrun` | 挪走 |
| `sources_snapshot` / `sources_grep` | `sources.snapshot` / `sources.grep` | 挪走 |

**改什么**

- 把 `_BASE_TOOL_SPECS` 收成 4 条（`shell.run`、`files.read`、`files.write`、`sources.read`），
  删掉的 9 条的 `_TOOL_DESCRIPTIONS`、handler、catalog、`TOOL_NAMES` 一起删
  （照 `tests/test_tool_face_removal.py` 的删除守卫写法：断言名字在四张表里都不存在）。
- 规格第 5 个 `finish` **不要凭空造**：如果确实需要"显式完成"信号，先改规格，
  再加一个真的有 handler 的工具；今天模型的完成动作是文本阶段，不是工具。
- 收窄后 `sources.snapshot` / `sources.grep` 的参数合并进 `sources.read`（规格 B1 的表），
  即把 `grep` 能力做成 `sources.read` 的可选参数（`pattern/context/limit/offset`，
  参照 `ports.py:587-595` 现有 `sources.grep` 的可选参数形状）。

**改在哪**

- `src/bobanana6/core/ports.py:552-674`（基表）、`:384-548`（`_TOOL_DESCRIPTIONS`）、
  `:744-764`（`_advertises` 的能力门可保留，但对应名字删掉后要同步）。
- `src/bobanana6/services/registry.py:79-105`（`TOOL_NAMES`；`consist._tool_missing` 读它）、
  `:733-755`（catalog）、`:445-727`（handler 定义）。
- 参数合并：`src/bobanana6/services/registry.py:556-587`（`source_read`/`source_grep` 两个 handler 合一）。

**B2 兼容性：必须显式失败，不许静默**

- **现状已成立**：未知工具返回 `ok=False` + `error_type="unknown_tool"` + 当前可用清单，
  `cause="model"`（`src/bobanana6/services/registry.py:216-225`），不是"找不到就当成没调用"。
- 要补的是**删除后的守卫**：删掉的名字不能残留在 `_TOOL_DESCRIPTIONS`/`TOOL_NAMES` 里
  （否则模型照着描述调、吃 unknown_tool，白烧轮次）。

**验收怎么判（机器判定）**

```bash
# 1) 可见面恰好 4 条，且都在
PYTHONPATH=src:. python - <<'PY'
from bobanana6.core.ports import ToolSet
from tests.fakes import FakeSemantics, FakeTask, FakeCheck, mini_ontology
ts = ToolSet(subtask="T-01", semantics=FakeSemantics(mini_ontology()), task=FakeTask(()),
             check=FakeCheck(), sources=object(), workspace=object(), has_deliverable=True)
names = {s.name for s in ts.specs()}
assert names == {"shell.run", "files.read", "files.write", "sources.read"}, names
print("TOOL_FACE", len(names))
PY
# 期望：TOOL_FACE 4
# 2) 线格式名（模型看到的）
PYTHONPATH=src:. python -c "from bobanana6.adapters.tool_names import wire_name; print(sorted(wire_name(n) for n in ['shell.run','files.read','files.write','sources.read']))"
# 期望：['files_read','files_write','shell_run','sources_read']
# 3) 被挪走的工具名必须显式失败（不是静默）
pytest tests/test_tool_face.py tests/test_tool_face_removal.py -q        # 全绿
pytest tests/test_services.py -q -k unknown_tool                        # 已有 unknown_tool 断言
# 4) 删除守卫：四个名字在任何一张表里都不出现
pytest tests/test_tool_face_removal.py -q
```

> 规格 §6 写"模型可见工具数 == 5"。按代码：可实现的数字是 **4**；第 5 个 `finish` 不存在。
> 若坚持 5，必须先给 `finish` 一个真 handler 并写进 `ports.py`，否则这条验收永远不可能为真。

---

## 4. 改动 C：plan.json 可编辑 + patch 留痕

**现状**：仓库里**没有** `plan.json`/`plan.patch.json`/五个新拒绝码：

```text
$ grep -rn "plan\.json\|plan\.patch" src tests acceptance        # 0 命中
$ grep -rn "target_not_derived\|absolute_deliverable\|block_id_mutated\|wiring_broken\|budget_mutated" src tests   # 0 命中
$ grep -d skip -rn "dump_plan" src tests                          # 0 命中
```

`SplitPlan` 只是内存对象（`src/bobanana6/core/model.py:686-711`）；报告只出摘要
（`src/bobanana6/report/builders.py:308-316`，只有 `shape/round/version/blocks/costs`）；
编译点唯一：`assemble_impl/runner.py:320`（`self.decomposer.split(...)`）。CLI 只有 `run`
（`src/bobanana6/cli.py:306-335`）。

**改什么**

- 新增 `src/bobanana6/decompose/plan_io.py`：
  - `dump_plan(plan) -> dict` / `load_plan(dict) -> SplitPlan`（JSON 序列化，字段与 `model.py:686-711` 一一对应）；
  - `apply_patch(plan_dict, patch_dict) -> dict`：patch **只记录偏离**，不复制整份 plan
    （规格 §4.3：`plan.patch.json` 与 `task.yaml` 并存，重跑 `yaml → 编译 → 叠 patch` 得到逐字相同的 plan）；
  - `validate(plan_dict, contract)`：复用 `core/split.py::check_split`（`:44-51` 的 `CHECKS`/`STRUCTURAL_CHECKS`）
    + 五条新码：`target_not_derived`、`absolute_deliverable`、`block_id_mutated`、`wiring_broken`、`budget_mutated`。
- 在 `runner.py:320` 之后、执行之前插入"若有 `--plan-patch` 则叠加并 validate"。
- `cli.py:306-335` 增加 `--plan-json` / `--plan-patch` 两个参数。

**不可改字段**（规格 §4.1 的"不可改"列必须由 validator 守住）：
块 `id`、预算字段（`Limits`/`PlanCosts`）、装配顺序（`depends_on` 派生）、判据 `target`。
可改：拆分边界、`reads` 的 `offset/limit`、每块工具白名单（≤5）、交付物名。

**验收怎么判（机器判定）**

```bash
# 1) 往返逐字相同
pytest tests/test_plan_io.py -q -k "roundtrip or replay"
#   新增节点：
#   test_plan_roundtrip_is_byte_identical
#   test_patch_replay_yields_the_same_plan
# 2) 五个拒绝码各一条负向
pytest tests/test_plan_io.py -q -k "target_not_derived or absolute_deliverable or block_id_mutated or wiring_broken or budget_mutated"
# 3) 手工端到端
python scripts/dump_plan.py examples/task.yaml --json > /tmp/p1.json
python scripts/dump_plan.py examples/task.yaml --plan-patch /tmp/p.patch.json --json > /tmp/p2.json
diff /tmp/p1.json /tmp/p2.json     # 期望：只有被 patch 的字段不同；重放再叠加一次 → 逐字相同
```

> 依赖：C 依赖 A（validator/拒绝码），A 的 parser 检查先在，`target_not_derived` 才有落点。
> 规格 §7 的顺序（A → B → C → D）成立；B 与 A 独立，可并行。

---

## 5. 改动 D：fewshot 配对库

**现状**：仓库里没有 fewshot 库。`grep -rn "fewshot" src tests` 唯一命中在
`acceptance/ab/agent-jd-research/input/refs/*.md`（别的研究任务的输入资料，不是本库）。

**改什么**

- 新增一个纯数据目录（建议 `acceptance/fewshot/`，与 `acceptance/` 现有的题/判据同域）：
  每条一个 `.md`，固定五段（规格 §5.1）：`## 症状`、`## 错的契约`、`## 为什么错`、
  `## 正确写法`、`## 判据`；`## 判据` 里必须出现一个**拒绝码**（`orphan_target`、
  `target_not_derived`、`absolute_deliverable` 等），且该码必须在代码里真实存在。
- 纪律（规格 §5.3）：只覆盖决策点，不覆盖表面格式；参与构造的题**不进评测集**；
  每条必须能挂到一个真实拒绝码上。
- 素材用规格 §5.2 的真实反例（v31/v32/v33），不编造。

**改在哪**

- 新增 `acceptance/fewshot/*.md`（数据）。
- 新增 `tests/test_fewshot_library.py`（机器判定）：解析每条的 `## 判据` 段、抽取拒绝码、
  断言 ∈ 代码里真实存在的码集合（`core/consist.py:36-51` 的 `CHECKS` +
  `core/split.py:44-51` + `core/assemble.py:48-55` + C 新增的五个）；
  再断言"构造集文件列表 ∩ 评测集文件列表 = ∅"。

**验收怎么判（机器判定）**

```bash
pytest tests/test_fewshot_library.py -q
# 新增节点：
#   test_every_sample_names_a_known_rejection_code
#   test_construction_set_is_disjoint_from_holdout
#   test_every_sample_has_the_five_sections
# 反证：把某条的拒绝码改成不存在的码 → 第一条必须红（改前/改后各跑一遍证明会红）
```

---

## 6. 验收总表（全部可机器判定）

| # | 验收 | 命令 | 期望 |
|---|---|---|---|
| A-1 | 绝对路径交付物名被拒 | `pytest tests/test_contract_parser.py -q -k absolute_deliverable` | 全绿（改前红） |
| A-2 | 正常契约 dump_plan 通过 | `python scripts/dump_plan.py examples/task.yaml --json >/tmp/plan.json && echo $?` | `0` |
| A-3 | 块数 > 0 且写块存在 | 见 A2 的 JSON 断言 | `PLAN_OK` |
| A-4 | 读块 reads 非空、写块覆盖 part 输出 | 见 A2 的 JSON 断言 | 无 `unwired parts` |
| A-5 | 四条负向全红 | `pytest tests/test_split.py tests/test_consist.py tests/test_contract_parser.py -q` | 全绿 |
| B-1 | 可见面恰 4 条（规格写 5，见 §3） | 见 B 的 `TOOL_FACE` 断言 | `TOOL_FACE 4` |
| B-2 | 被挪走的工具名显式失败 | `pytest tests/test_services.py -q -k unknown_tool` | 全绿 |
| B-3 | 删除后无残留 | `pytest tests/test_tool_face_removal.py -q` | 全绿 |
| C-1 | plan 往返逐字相同 | `pytest tests/test_plan_io.py -q -k roundtrip` | 全绿 |
| C-2 | patch 重放得到同一 plan | `pytest tests/test_plan_io.py -q -k replay` | 全绿 |
| C-3 | 五个新拒绝码各一条负向 | 见 C 的 `-k` 命令 | 全绿 |
| D-1 | 每条 fewshot 带真实拒绝码 | `pytest tests/test_fewshot_library.py -q` | 全绿 |
| D-2 | 构造集与留出集无交集 | 同上 | 全绿 |

> 机器判定的统一口径：**pytest 节点 id 必须存在且全绿**；不许用 `grep 文档里有某句` 当验收
> （外部调研的实测结论：按短语匹配自动校验的误报率 34–63%，见本文 §9 参考）。

---

## 7. 与规格的偏差清单（按代码为准）

| # | 规格原文 | 实际 | 处理 |
|---|---|---|---|
| 1 | `bb6_agent.py:238` 单 agent 改名"已修" | `:238` 仍有 `.bb6_done` 兜底（仅 `not dels` 分支） | 文档按"兜底仍在"验收；A1 要改掉它 |
| 2 | `target = json.dumps(dels[0]["name"])` | `… if dels else ".bb6_done"` | 同上；规则 1 在 `dels` 空时不成立 |
| 3 | `registry.py:676` workdir 进 `relative_parts()` | 读在 `:682`；`relative_parts` 在 `workspace.py:289` | 以 `registry.py:682` + `workspace.py:641/289` 为准 |
| 4 | `strategies.py:425` 一个交付物一个写块 | `:425` 是 docstring；循环在 `:428-433` | 以 `:428-433` 为准 |
| 5 | `:476` 塞了"用 shell.run 干活 / 别传 workdir" | 两句跨 `:474-494`，"别传 workdir"在 `:490` | 以 `:474-494`（重点 `:490`）为准 |
| 6 | 工具面 13 → 5，保留 `finish` | 13 成立（起始可见面）；`finish` 0 命中 | 目标面是 **4**；`finish` 要么删、要么改规格 |
| 7 | `scripts/dump_plan.py` | `scripts/` 目录不存在，`dump_plan` 0 命中 | A2 新建 |
| 8 | plan.json / patch / 五个拒绝码 | 全部 0 命中 | C 新建 |
| 9 | fewshot 配对库 | 不存在（仅别的研究任务输入资料里有词） | D 新建 |
| 10 | `bb6harbor/bb6_agent.py` | 不在本仓库，实际在 `/root/bb6harbor/`（526 行） | 见 §0 边界 |

---

## 8. 不做 / 风险

**不做**（沿用规格 §7 的非目标，本仓库开发纪律 `AGENTS.md` §6）：

- 不动 decompose 的策略选择；不动装配四道门；不引入新依赖。
- 不把 `target` 做成独立可编辑；不把 `notes` 当提示通道。
- 本阶段"只找不改"：本文只写"改什么/改在哪/怎么判"，**没有改任何代码**。

**风险**

1. **适配器侧改动本仓库测不到**（§0）：A1 的归一、A2 的"开跑前自检"都在 `/root/bb6harbor`，
   需要那边的独立验收（或先在本仓库 parser 落同一不变量，用 1650 条测试兜住）。
2. **13→4 与规格的"5"冲突**：照规格硬做会引入一个没有 handler 的 `finish`，
   模型照菜单调 → 吃 `unknown_tool`（`registry.py:216-225`）。建议先改规格再动代码。
3. **B 收窄会动 `TOOL_NAMES`**：它被 `consist._tool_missing` 当"部署能服务什么"用
   （`registry.py:76-78` 的注释；`runner.py:210` 喂给判定），删漏一个名字会让
   `spec.requires` 误报"能力不可用"。
4. **C 的 patch 语义**：只记录偏离、不复制整份 plan，否则"逐字相同"的验收会退化成
   "看起来差不多"。必须用 `diff`/字节比较，不许用"字段都在"。

---

## 9. 参考（外部，仅用于验收写法）

- file:line 引用只有在声明"解析于哪个 revision"时才合法；校验只做"文件存在 + 行号在范围内"，
  不要做行文本短语匹配（实测误报 34–63%）。本文开头已锚定 `5f7b74b` 与 `bb6_agent.py` 的 md5。
- 负向测试按"不变量"组织，断言写 `is False` 而不是 `not x`；"应拒绝"分支不许用 `pass` 或
  `except Exception: pass` 糊过去。
- 验收只认可执行测试（pytest 节点），`grep 文件里有某句` 只配做便宜的前置门。

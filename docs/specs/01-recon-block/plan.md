# plan：读块（recon）与读自由 —— 落点

对应 `spec.md` R1–R6。**frame 任务无关**；aoci 的判据仍归 `check_entries.py` 与 `contracts/aoci-batch.yaml`。

## 1. 新增

| 文件 | 作用 |
|---|---|
| `tools/make_refs.py` | 导出参考快照到 `_run/ref/`：任务自己声明要导什么（aoci 这批导 grammar / rules / examples），脚本只负责搬 |
| `contracts/recon.yaml` | **通用** recon 契约模板：sources = 调用方给的 ref 清单；deliverable = `frame`（四键）；constraint = `check_frame.py` |
| `tools/check_frame.py` | 只校验通用结构（R4）：理解长度、sources 三键、路径存在、open_questions 是数组、**出现任务专属键判 overfit** |

## 2. 改动

| 文件 | 改什么 |
|---|---|
| `tools/aoci_selfhost.py` | ① `process_batch()` 前插 `run_frame_stage(refs=[grammar, rules, examples])`；② `render_materials()` 删自抄配额，改成引 `_run/ref/*` 与 `frame.json`；③ `render_contract()` 加 `__REFS__` / `__FRAME__` |
| `contracts/aoci-batch.yaml` | 加 `reference:` 段；notes 删自抄规则，改为「先读 grammar 与 examples」 |
| E 字母 | 由 `render_materials` 按 `wc -l` 算并写进素材；`check_entries.py` 增加「条目 E 必须与素材一致」的判据 |

## 3. frame.json（任务无关）

```json
{
  "understanding": "≥80 字：做什么、交付什么形态、判据在哪份文件的哪一节",
  "sources": [{"ref": "...", "locator": "/abs/path", "purpose": "后面哪一步用它"}],
  "risks": ["可选"],
  "open_questions": []
}
```

**不含** `limits` / `tag_rules` / `schema` —— 出现即判 `overfit`。
aoci 的字段配额、E 档边界、A/B 字母表全部由 `_run/ref/entry-grammar.md` 承载，模型读它，不抄进 frame。

## 4. 开关

```
BB6_FRAME_STAGE=1   默认开
BB6_FRAME_STAGE=0   旧路径（对照用）
```

## 5. 交付顺序

```
① make_refs.py + check_frame.py（纯确定性，先写单测）
② contracts/recon.yaml 跑一次真 recon，人工看 frame 对不对（重点：它有没有把 aoci 判据往里塞）
③ 接进 process_batch（默认开）
④ 删 notes 的转述 + 加 E 一致性判据（同一 commit）
```

## 6. 不动的

```
src/bobanana6/**        判定内核一行不改
tools/check_entries.py  只加一条 E 一致性判据
```

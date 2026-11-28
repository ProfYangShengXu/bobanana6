# CONFLICTS.md

约束、冲突与归因。三类分歧分开报，不合并（`AGENTS §6`）。

## 硬约束（含「这条约束为什么存在」）

| id | kind | target | rationale |
|---|---|---|---|
| `E-schema` | execution | `entries` | 候选覆盖 + Entry 单行结构 + F/R/A/S 配额；输入是答案自己带的 files payload |

## 分歧

- 盲区 BlindSpot: 0
- 冲突 Conflict: 0
- 口径不一致 DefinitionMismatch: 0

## 收敛

- 决策: `arbitrate`
- 说明: no block produced a candidate

## 归因

- failure: assembly failed on 2 block(s)
- blame: `model`
- confidence: `likely`
- experiment: `trace`
- actions: `switch_worker`, `replenish_semantics`, `rearrange_context`
  - evidence: `produce_failure(T-01)`

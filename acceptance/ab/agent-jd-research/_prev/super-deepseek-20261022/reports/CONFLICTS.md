# CONFLICTS.md

约束、冲突与归因。三类分歧分开报，不合并（`AGENTS §6`）。

## 硬约束（含「这条约束为什么存在」）

| id | kind | target | rationale |
|---|---|---|---|
| `AUTO-T-01` | presence | `T-01` | every block needs at least one decidable constraint (split.verifiable) |
| `AUTO-T-02` | presence | `T-02` | every block needs at least one decidable constraint (split.verifiable) |
| `AUTO-T-03` | presence | `T-03` | every block needs at least one decidable constraint (split.verifiable) |
| `AUTO-T-04` | presence | `T-04` | every block needs at least one decidable constraint (split.verifiable) |
| `AUTO-T-05` | presence | `T-05` | every block needs at least one decidable constraint (split.verifiable) |
| `AUTO-T-06` | presence | `T-06` | every block needs at least one decidable constraint (split.verifiable) |
| `AUTO-T-07` | presence | `T-07` | every block needs at least one decidable constraint (split.verifiable) |
| `AUTO-T-08` | presence | `T-08` | every block needs at least one decidable constraint (split.verifiable) |
| `AUTO-T-09` | presence | `T-09` | every block needs at least one decidable constraint (split.verifiable) |
| `AUTO-T-10` | presence | `T-10` | every block needs at least one decidable constraint (split.verifiable) |
| `AUTO-T-11` | presence | `T-11` | every block needs at least one decidable constraint (split.verifiable) |
| `AUTO-T-16` | presence | `T-16` | every block needs at least one decidable constraint (split.verifiable) |
| `C-interview-bank-60` | custom | `output/interview-bank.md` | 14 个方向共读了上百份材料，60 道是底线 |
| `C-jd-matrix-covers-14` | custom | `output/jd-matrix.md` | 矩阵必须覆盖 12 家公司，表头+分隔各 1 行，正文至少 26 行 |
| `C-roadmap-staged-6` | custom | `output/roadmap.md` | 攻略是主件，超级版要求 6 阶段 / 4000 字 |
| `C-system-design-has-framework` | custom | `output/system-design.md` | 系统设计是超级版新增的主件之一，必须成篇且分小节 |

## 分歧

- 盲区 BlindSpot: 0
- 冲突 Conflict: 0
- 口径不一致 DefinitionMismatch: 0

## 收敛

- 决策: `deliver`
- 说明: exactly one admissible candidate

## 归因

- failure: assembly failed on 2 block(s)
- blame: `model`
- confidence: `likely`
- experiment: `trace`
- actions: `switch_worker`, `replenish_semantics`, `rearrange_context`
  - evidence: `tool_result(T-01)`
  - evidence: `tool_result(T-01)`
  - evidence: `produce_failure(T-01)`
  - evidence: `tool_result(T-02)`
  - evidence: `produce_failure(T-02)`
  - evidence: `tool_result(T-04)`
  - evidence: `produce_failure(T-04)`
  - evidence: `produce_failure(T-05)`
  - evidence: `produce_failure(T-05)`
  - evidence: `tool_result(T-07)`
  - evidence: `tool_result(T-07)`
  - evidence: `tool_result(T-08)`
  - evidence: `produce_failure(T-08)`
  - evidence: `produce_failure(T-08)`
  - evidence: `produce_failure(T-09)`
  - evidence: `tool_result(T-10)`
  - evidence: `tool_result(T-12)`
  - evidence: `produce_failure(T-12)`
  - evidence: `tool_result(T-13)`
  - evidence: `tool_result(T-13)`
  - evidence: `tool_result(T-13)`
  - evidence: `produce_failure(T-14)`
  - evidence: `tool_result(T-15)`
  - evidence: `produce_failure(T-15)`
  - evidence: `tool_result(T-16)`
  - evidence: `tool_result(T-16)`
  - evidence: `produce_failure(T-16)`

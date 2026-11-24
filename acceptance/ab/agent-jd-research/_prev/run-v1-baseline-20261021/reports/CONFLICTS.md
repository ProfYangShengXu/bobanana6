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
| `AUTO-T-12` | presence | `T-12` | every block needs at least one decidable constraint (split.verifiable) |
| `AUTO-T-13` | presence | `T-13` | every block needs at least one decidable constraint (split.verifiable) |
| `AUTO-T-14` | presence | `T-14` | every block needs at least one decidable constraint (split.verifiable) |
| `AUTO-T-15` | presence | `T-15` | every block needs at least one decidable constraint (split.verifiable) |
| `AUTO-T-16` | presence | `T-16` | every block needs at least one decidable constraint (split.verifiable) |
| `AUTO-T-20` | presence | `T-20` | every block needs at least one decidable constraint (split.verifiable) |
| `C-interview-bank-has-questions` | custom | `output/interview-bank.md` | 题库至少 25 道题（材料里真题远超这个数） |
| `C-jd-matrix-has-companies` | custom | `output/jd-matrix.md` | JD 矩阵必须是一张真表（表头+分隔+至少 6 行公司），不是散文 |
| `C-roadmap-is-staged` | custom | `output/roadmap.md` | 攻略要有至少 5 个阶段且正文不少于 2000 字 —— 这是这份交付物的主件 |

## 分歧

- 盲区 BlindSpot: 0
- 冲突 Conflict: 0
- 口径不一致 DefinitionMismatch: 0

## 收敛

- 决策: `deliver`
- 说明: exactly one admissible candidate

## 归因

- failure: assembly failed on 14 block(s)
- blame: `model`
- confidence: `likely`
- experiment: `trace`
- actions: `switch_worker`, `replenish_semantics`, `rearrange_context`
  - evidence: `tool_result(T-01)`
  - evidence: `tool_result(T-01)`
  - evidence: `tool_result(T-01)`
  - evidence: `tool_result(T-01)`
  - evidence: `produce_failure(T-01)`
  - evidence: `tool_result(T-02)`
  - evidence: `tool_result(T-02)`
  - evidence: `tool_result(T-02)`
  - evidence: `tool_result(T-02)`
  - evidence: `produce_failure(T-02)`
  - evidence: `tool_result(T-03)`
  - evidence: `tool_result(T-03)`
  - evidence: `produce_failure(T-03)`
  - evidence: `tool_result(T-04)`
  - evidence: `tool_result(T-05)`
  - evidence: `tool_result(T-05)`
  - evidence: `tool_result(T-05)`
  - evidence: `tool_result(T-05)`
  - evidence: `tool_result(T-05)`
  - evidence: `tool_result(T-05)`
  - evidence: `tool_result(T-05)`
  - evidence: `tool_result(T-05)`
  - evidence: `tool_result(T-05)`
  - evidence: `produce_failure(T-05)`
  - evidence: `tool_result(T-06)`
  - evidence: `tool_result(T-06)`
  - evidence: `tool_result(T-06)`
  - evidence: `tool_result(T-06)`
  - evidence: `tool_result(T-06)`
  - evidence: `tool_result(T-06)`
  - evidence: `tool_result(T-06)`
  - evidence: `tool_result(T-06)`
  - evidence: `tool_result(T-06)`
  - evidence: `tool_result(T-06)`
  - evidence: `tool_result(T-06)`
  - evidence: `tool_result(T-06)`
  - evidence: `tool_result(T-06)`
  - evidence: `tool_result(T-06)`
  - evidence: `produce_failure(T-06)`
  - evidence: `tool_result(T-07)`
  - evidence: `tool_result(T-07)`
  - evidence: `produce_failure(T-07)`
  - evidence: `tool_result(T-08)`
  - evidence: `tool_result(T-08)`
  - evidence: `tool_result(T-08)`
  - evidence: `produce_failure(T-08)`
  - evidence: `produce_failure(T-09)`
  - evidence: `tool_result(T-10)`
  - evidence: `tool_result(T-10)`
  - evidence: `tool_result(T-10)`
  - evidence: `tool_result(T-10)`
  - evidence: `tool_result(T-10)`
  - evidence: `tool_result(T-10)`
  - evidence: `produce_failure(T-10)`
  - evidence: `produce_failure(T-11)`
  - evidence: `produce_failure(T-12)`
  - evidence: `produce_failure(T-12)`
  - evidence: `tool_result(T-13)`
  - evidence: `tool_result(T-13)`
  - evidence: `tool_result(T-13)`
  - evidence: `tool_result(T-13)`
  - evidence: `tool_result(T-13)`
  - evidence: `tool_result(T-13)`
  - evidence: `tool_result(T-13)`
  - evidence: `tool_result(T-13)`
  - evidence: `tool_result(T-13)`
  - evidence: `tool_result(T-13)`
  - evidence: `produce_failure(T-13)`
  - evidence: `tool_result(T-14)`
  - evidence: `tool_result(T-14)`
  - evidence: `tool_result(T-14)`
  - evidence: `tool_result(T-14)`
  - evidence: `tool_result(T-14)`
  - evidence: `tool_result(T-14)`
  - evidence: `produce_failure(T-14)`
  - evidence: `tool_result(T-15)`
  - evidence: `tool_result(T-15)`
  - evidence: `tool_result(T-15)`
  - evidence: `tool_result(T-15)`
  - evidence: `tool_result(T-15)`
  - evidence: `tool_result(T-15)`
  - evidence: `tool_result(T-15)`
  - evidence: `tool_result(T-15)`
  - evidence: `tool_result(T-15)`
  - evidence: `tool_result(T-15)`
  - evidence: `produce_failure(T-15)`
  - evidence: `produce_failure(T-15)`
  - evidence: `tool_result(T-16)`
  - evidence: `tool_result(T-16)`
  - evidence: `tool_result(T-16)`
  - evidence: `tool_result(T-16)`
  - evidence: `tool_result(T-16)`
  - evidence: `tool_result(T-16)`
  - evidence: `tool_result(T-16)`
  - evidence: `produce_failure(T-16)`
  - evidence: `tool_result(T-17)`
  - evidence: `produce_failure(T-17)`
  - evidence: `tool_result(T-18)`
  - evidence: `tool_result(T-18)`
  - evidence: `tool_result(T-18)`
  - evidence: `tool_result(T-18)`
  - evidence: `tool_result(T-18)`
  - evidence: `produce_failure(T-19)`
  - evidence: `tool_result(T-20)`
  - evidence: `tool_result(T-20)`
  - evidence: `tool_result(T-20)`
  - evidence: `tool_result(T-20)`
  - evidence: `produce_failure(T-20)`

# tasks：节点图契约的验收判据

> 每条都给 **绿（该过）/ 红（该拒）/ 反向（删掉实现后必须失败）**。
> 判据外置：能用脚本断言的，不靠人眼看。

## T1 旧契约等价解析（最高优先）

```
素材   contracts/exam-csc3170-lec07/task.yaml（旧语法，2 源 1 产物 1 判据）
绿    新解析器产出 4 块：T-01 读 lecture、T-02 读 style、T-03 写 doc、V3 验收
      块 id / inputs / output / output_fields 与旧路径逐字相同
红    少一个 locator 的 material → notADeclaredNode 之类的具名错误，不许静默补
反向  把 merge 默认改成 auto 但不给 merge 开关 → 块数变 3，T1 必须红
```

## T2 合并开关决定块数

```
素材  同上契约（1,717 B + 11,555 B 两份材料）
绿    merge: never ×2  → 2 读块（4 块总计）
      merge: auto  ×2  → 1 读块（3 块总计，两块合计仍在单块预算内）
红    merge 未声明 → 按 spec §5「未定」处理：报 missingMergePolicy，不许默认
反向  把 merge 逻辑删掉 → 两种写法都出 2 块，T2 红
```

## T3 判据地址

```
绿    constraint.target: doc（product）→ 通过
红    product 上写 cut: bytes          → productIsCheckable
红    constraint.target: lecture（material）→ checkTargetNotProduct
反向  去掉 C5 校验 → 红的两条变成通过，T3 红
```

## T4 无环

```
绿    a(material) → b(product) → c(product)  → 拓扑序 a,b,c
红    a → b → a                              → cyclicGraph，解析期拒
红    depends_on 指向未声明的 ref            → notADeclaredNode
反向  注释掉拓扑排序 → 环的契约能解析成功，T4 红
```

## T5 part 异构

```
素材  两份 material，compress 分别是 plain / toc
绿    interfaces 里两个 part 的 schema 不同，且写块 brief 里两种列都列出来
红    假定所有 part 同构（沿用 _deliverable_fields 的单一 descriptor）→ 编译期拒
反向  把 interfaces 改回单一 descriptor → T5 红
```

## T6 legacy 策略映射

```
绿    --strategy module + 旧契约 → 块数与旧代码逐块 diff 为空
      --strategy field  + 旧契约 → 同上
红    旧契约里出现 nodes 键      → 走新路径，不许再按 legacy 解析
反向  删掉 legacy 映射 → 旧契约无法解析，六个历史契约全部失败，T6 红
```

## T7 notes 一个字不丢

```
绿    guidance 文本的 sha256 == 原 notes 文本的 sha256
红    guidance 里少了任何一个硬性数字（8 行术语 / 8 道自测 / ≥3 行批判点）→ 拒
反向  把「删掉重复数字」的优化合进来 → T7 红
```

## T8 回归与门禁

```
绿    全量 pytest 通过数 >= 基线（33 failed 是 Windows 环境差异，单独记）
      arch_guard 全绿：core/ 仍无模型、无 outbound 边
      tests 里 shape 断言删除的条数 == 新增 T1/T2 正反例的条数
红    为了过测试而 skip 任何一条既有断言 → 直接判不合格
反向  GRAPH_SPLIT=0 时旧路径必须完全不变（同一契约两次运行产出的计划 json 逐字节相同）
```

## T9 等价回归报告（交付时必须附）

```
① 旧路径块数 / 新路径块数，逐块列 id + inputs + output
② 差异清单：哪些块消失了、为什么（合并）、省了多少轮调用
③ 没被走到的出口（spec §5 的四条未定项各自对应哪条路径没覆盖）
```

## T10 desc 注入（R8）

```
绿    读块 brief 头部出现「使用说明（不是内容来源）」+ 该材料 desc
      写块 brief 出现自己产物 desc + 上游节点 desc
红    单个 desc > 80 字            → descOverBudget
红    同一块收到的 desc 合计 > 400 字 → descOverBudget（不许静默截断）
红    desc 与 guidance 文本重复率 > 80% → descDuplicatesGuidance
反向  去掉注入 → 块 brief 里搜不到 desc 原文，T10 红
观察  注入后读块首个工具调用是 sources.read 的比例不下降（防「照 desc 编」）
```

## 顺序

```
T1 → T2 → T3 → T4（解析层）→ T5（接口层）→ T6 → T7 → T10 → T8 → T9
前四条全绿之前，不许动 GRAPH_SPLIT 的默认值。
```

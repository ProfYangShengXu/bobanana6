# plan：节点图契约的落点

> 配套 `spec.md`（R1–R7）。**只写落点，不写第二套实现。**

## 1. 改动顺序（不许跳）

```
① contract/parser.py      新增 nodes 解析 + 五条准入校验
② contract/types.py       TaskContract 加 nodes；sources/deliverables 变成 property 视图
③ decompose/strategies.py 新增 split_by_graph()；旧六条路留兼容壳
④ core/split.py           declared_layers 支持两类节点混排
⑤ cli.py                  --strategy 标 deprecated，新增 graph（默认关）
⑥ 等价回归（tasks.md T1/T6）通过后，才把 GRAPH_SPLIT 默认打开
```

## 2. 逐文件落点

### contract/parser.py

```
现状   14 个顶层键白名单；sources[] 逐项要求 locator；depends_on 只接受 deliverables 名
改法   根键保留 task_id/goal/version/limits/constraints/blind/unmapped/statement/content_checks/coverage
       新增 nodes: [...]；旧 sources/deliverables 作为 legacy 输入（解析后转成 nodes）
新增校验
       C1 material 必须有 locator|explore|inline 之一
       C2 product 必须有 schema 且非空
       C3 depends_on 的每个名字必须是已声明节点 ref（错误码沿用 notADeclaredNode）
       C4 拓扑排序无环（错误码 cyclicGraph）
       C5 constraint.target 只能指向 product（错误码 checkTargetNotProduct）
```

### contract/types.py

```
TaskContract.nodes: tuple[Node, ...]
TaskContract.sources / .deliverables  →  property，由 nodes 投影（旧调用方逐字不变）
Node: kind / ref / schema / depends_on / cut / compress / merge / guidance / locator / explore / inline
```

### decompose/strategies.py

```
新增  split_by_graph(contract, ontology, recon, *, budget)
      ├─ 每个 material：按 cut 产窗口 → merge 决策 → 读块 part-NN.csv
      ├─ 每个 product：一个写块，inputs = 相关 parts + 声明的上游产物
      └─ shape = "graph"
保留  split_by_source / by_field / by_module / by_dependency / read_then_product
      仅作 --strategy legacy 映射的实现，不再被默认路径调用
删掉  无（旧路径删不得，兼容期要留着做等价对比）
```

### assemble_impl/produce.py（R8 唯一跨出三目录的落点）

```
brief 的构造在这里（authorized_sources 一带，produce.py:171/285/486）
新增  每个 brief 头部一段：
        "使用说明（不是内容来源）：<该节点的 desc>"
落点  读块 brief ← 它所读材料的 desc；写块 brief ← 自己产物的 desc + 上游节点 desc
预算  沿用既有的 _brief_size() 记账（produce.py:528），desc 计入同一份预算
      合计上限 400 字，超了在编译期报 descOverBudget
```

这条是本次唯一需要动 `assemble_impl/` 的改动。理由：brief 是唯一注入点，绕开它就得在别处再拼一遍提示词 —— 那会是第二套实现。

### core/split.py

```
declared_layers(contract)   输入从 deliverables 换成 nodes（material 层号恒为 0）
check_split(...)            新增两条：part schema 逐块可查、写块不得引用未产出的 part
```

### cli.py

```
--strategy          默认值从 "source" 改为 "graph"，但由环境开关 GRAPH_SPLIT 控制是否真的走图
                    取值校验保留 legacy 四个值（打 deprecation 警告，不报错）
GRAPH_SPLIT=0       走旧路径（默认 0，等价回归通过后改 1）
```

## 3. 开关与回滚

```
GRAPH_SPLIT     默认 0 —— 解析器与切分器都保留旧路径，开关一关即回滚
LAYERED_SPLIT   不动（read_then_product 的反证开关）
SIZE_AWARE_SPLIT 不动（读层按大小切/合的反证开关）
```

回滚方式：`GRAPH_SPLIT=0`，**不需要回滚代码**。所以两条路径必须同时存在一段时间，且旧路径一个字节都不改。

## 4. 需要新增的机制（只有两处）

```
① part 异构的接口表
   现在：interfaces[part] = "schema:" + "|".join(所有产物字段)
   要改：interfaces[part] 由该 material 的 compress 决定，逐块记账
   代价：写块收到的是「N 种形状的 part」，brief 里要说明每一种的列

② merge 决策
   现在：source 策略不合并（一源一块）；read_then_product 按预算合并
   要改：合并与否由节点声明（auto / never），不再由策略隐式决定
```

## 5. 不动的东西（明确写出来，防止顺手重写）

```
core/model.py / agentloop/ / services/ / adapters/ / sources/
      —— 切分与契约的改动不出 contract/ decompose/ core/split.py 三个目录
      （唯一例外：R8 的 desc 注入点必须落在 assemble_impl/produce.py 的 brief 构造里）
judgement 语义（reference/judgement.md 的五种 kind）
工具面（reference/tools.md 的 8 个入口）
提示词六段（reference/prompt.md）
```

## 6. 风险

```
① 块数语义变了：同一份契约旧 4 块、新 3 块（小材料被合并）
   ⇒ 成本与失败半径都变，等价回归必须逐块比，不能只比总数
② tests 里大量 shape="pipeline"/"layered"/"star" 断言会失效
   ⇒ 照仓库规矩：删旧断言的同时补新契约的正例与反例，不许 skip 换绿
③ 兼容期两条解析路径并存，容易出现「新契约被旧路径吃掉」
   ⇒ 解析器必须显式判版本：有 nodes 键走新路径，否则走 legacy，不许猜
```

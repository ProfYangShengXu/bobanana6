# spec：节点图契约（material / product 统一）

> 变更类型：契约 schema + 切分结构
> 依据：`AGENTS.md` §0.5 SDD。提出：2026-11-25，由「切口靠命令行决定」这件事触发。
> 状态：**未实作**。本文只定行为，不写第二套实现。

## 1. 现象

```
① 切口由命令行决定，契约本身说不清自己该怎么切
   --strategy source / field / module / single 四个值，描述的都是「切口落在哪」
   同一份契约换一个参数就是另一种形状，而契约文本一个字都没变

② 小材料独占整块
   exam-csc3170-lec07 里 style.md 只有 1,717 B（体例样例），
   在 source 策略下仍然是一个完整读块 —— 一个 1.7 KB 的文件烧掉一整轮调用

③ 源 → 产物是真依赖，但没有进计划
   写块的 inputs=() 不代表「不需要源」，而是「源已经在工作区里了」。
   这条边靠工作区隐式传递，切分器看不见它 —— 于是块数与源的大小无关

④ 大源切不切取决于写没写 depends_on
   同一份 500 KB 的文件：
     没写 depends_on → split_by_source 一源一块，不切，整份塞进一块
     写了 depends_on → 读层按字节切窗口，切成 8 块
   两种结果之间相差 8 倍，而判断依据跟「文件多大」没有关系
```

## 2. 核心决定

**把 `sources` 与 `deliverables` 统一成 `nodes`，两种 kind：`material` / `product`。**

**切分只剩一条路径**：

```
material 节点 ×N  →  按 cut 产读块（可合并）  → part-*.csv
product  节点 ×M  →  一块一产物              → <产物>
每个写块          →  自动追加一个 verify 块
```

**切法由「这个输出有没有判据地址」决定，不由它是源还是产物决定**：

```
有判据地址（product）  按 schema 切、一块一份、不可合并、不可按字节切
没有判据地址（material）按字节切、可合并、可整体塞进一块
```

## 3. 行为规格

### R1 节点声明

每个节点两个必填：`kind`（material / product）、`ref`（唯一名，判据与依赖都用它寻址）。

`material` 必须声明**物化方式三选一**，不许留空：

```yaml
locator: path或url      # 已有文件/网址
explore: web|fs|db      # 无文件，探索得来（规划期不知道几份）
inline: |               # 内容直接写进契约
```

`product` 必须声明 `schema`（字段名 → 类型），这是判据与装配的接口。

### R2 块数规则

```
读块数 = 按 cut 切分并（可选）合并之后剩下的窗口数
merge: auto    允许把小材料并进邻块（默认待定，见 §5）
merge: never   该材料独占一块，永不被合并
```

`cut` 取值：`none | bytes | field | module`。`bytes` 按行切窗口，行边界是仓库既有约定（`sources.read` 用 offset/limit 寻址）。

### R3 判据地址

`constraint.target` 指向节点 `ref`，且**只允许指向 product**。

推论（这两条是硬约束，不是建议）：

```
product 不接受 cut: bytes   —— 切了就没有单片可取件
product 不参与 merge        —— 合了判据找不到地址
```

### R4 依赖与无环

`depends_on` 可指向 material 或 product。解析期做一次拓扑排序，**有环即拒**（具名错误码，不许留到运行期）。

层号 = 依赖深度；同层零依赖可并行；跨层按序。

### R5 part 异构

每个读块吐出的 `part-*.csv`，其列由该 material 的 `compress` 决定。**写块的接口表必须逐 part 记录 schema，不许假定同构。**

现有 `_deliverable_fields()` 假定所有 part 共用一份 descriptor —— 这条假定必须被替换。

### R6 旧语法兼容

迁移期旧契照样能解析：`sources[]` → `kind: material`，`deliverables[]` → `kind: product`，`--strategy X` → 各 material 的 `cut` 默认值。等价性判据见 `tasks.md` T1。

### R7 notes 保留，一个字不改

契约 `notes` 原文迁到对应 product 节点的 `guidance`。

**不许以「notes 与 checker 写了同一组数字」为理由删数字。** 一边是给 worker 的规格，一边是验规格的闸门，两者写同一组数字是设计，不是冗余。删了 worker 只能猜。

### R8 每个节点一段短散文 `desc`，注入给消费它的块

`material` 和 `product` 都允许并推荐写 `desc`：**这一段是使用说明，不是内容。**

```
material.desc  →  注入给【读这块材料】的读块（告诉它为什么读、要压出什么）
product.desc   →  注入给【写这份产物】的写块，以及所有 depends_on 它的下游块
```

注入位置在块 brief 的**头部**，并且必须带一行 frame，明说这段是使用说明而非材料：

```
以下是 X 的使用说明（不是内容来源，不许把这里的句子当素材）：
<desc>
```

三条硬约束（都要在解析期校验，不满足即拒）：

```
D1 desc 只写「这是什么 / 怎么用它 / 不许做什么」，不写具体内容
   反例：desc: "本讲讲哈希冲突的三种解法：链地址、开放定址、再哈希"
   理由：写完模型就照 desc 编，不读源 —— 这正是「二手转述代替原文」那条老坑
D2 单个 desc ≤ 80 字；同一块收到的 desc 合计 ≤ 400 字
   超了报 descOverBudget（具名错误，不许静默截断）
D3 desc 不得与 guidance 重复
   guidance 说「整体怎么做」，desc 说「这一件是什么」；互相抄等于双倍 token
```

**这条是有意用「可读性」换「机器可判性」**：散文能表达枚举表达不了的意图（"结构照它、内容一句都不许抄"），代价是它本身不可判。所以 desc 不承担判据职责，判据仍只挂在 `constraints` 上。

## 4. 反例（改的时候会撞上的）

```
① 两份 product 合并成一块         → partition 互斥失效、约束挂载点丢失
② product 上写 cut: bytes         → 切完没有单片能被判据取件
③ 无环检查缺位                    → 运行期才发现环，顺序不确定，重跑不可复现
④ 假定所有 part 同构              → 逐源配压缩方式时静默丢列
⑤ 以「去重」为名删 notes 里的数字 → worker 没有规格，判据照旧拒，表现为「模型不听话」
⑥ 把 exploration 源当成已知扇出   → 计划期写死块数，物化后对不上
⑦ desc 里写具体内容              → 模型照 desc 编，不读源；「二手转述代替原文」重演
⑧ desc 无长度上限                → 10 份材料各 200 字，每块先吃 2000 字说明书
```

## 5. 未定（明确列出，不许在实作里偷偷定）

```
① compress 的取值集合：plain / toc / summary 三档够不够
② merge 默认值：auto 还是 never（影响块数与成本的默认语义）
③ 探索型源的扇出上限：不定上限就不许放开 explore
④ version / goal 在节点图里的落点（根键 or 节点级）
```

这四条没定之前，`GRAPH_SPLIT` 保持默认关。

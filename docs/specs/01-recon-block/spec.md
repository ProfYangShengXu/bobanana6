# spec：读块（recon）与读自由

> 变更类型：提示词结构 + 切分结构 + 一个通用 gate
> 依据：`AGENTS.md` §0.5 SDD。提出：2026-11-25，由 AOCI 自举连挂三次触发。

## 1. 现象

```
① 块在猜任务背景
   契约 notes 里只有几行二手转述，模型从转述里重建规则 → E 规模 58/96 全标 T
② 契约的错要跑到模型里才发现
   sources.xxx 点号写法被判成「不存在的工具」，三个 block 全红，模型时间已经花了
③ 产出像样，但说不清它是照规则写的还是照转述猜的
```

## 2. 核心决定

**读块只交两样东西：任务全局理解 + 后续要读的文件地址。**

不是判据表，不是字段限额，不是标签字典——那些属于**具体任务**，由各自的契约和校验器负责。
读块的产出必须**任务无关**，这样任何任务（索引、讲义、代码改造）都能复用同一个 recon 契约。

## 3. 行为规格

### R1 每个任务先跑一个读块

执行前必须产出 `frame.json`。没有 frame 不许起执行块。

### R2 读块对读完全自由

可读 `_run/ref/` 下任意文件、grep、分段、反复读。**不设次数上限**（只计 budget）。
读的成本远低于猜错。

### R3 frame 只描述「任务是什么」和「还要读什么」

```json
{
  "understanding": "一段话：这次要做什么、交付什么形态、判定口径写在哪份文件的哪一节",
  "sources": [
    {"ref": "grammar",  "locator": "/abs/path/entry-grammar.md", "purpose": "写条目时对照字段配额"},
    {"ref": "examples", "locator": "/abs/path/examples.md",      "purpose": "照样式写，不自己造"}
  ],
  "risks": ["可选：已知会踩的坑"],
  "open_questions": []
}
```

**frame 里不许出现任务专属的判据**（字段长度、枚举表、配额）。出现即判红——
那是契约和校验器的事，写进 frame 会让 recon 变成第二套判据。

### R4 frame 可机器校验，但只校验通用结构

```
understanding   非空，≥ 80 字（太短说明没读）
sources         ≥ 1 条；每条三个键齐全；locator 指向的文件真实存在
purpose         非空（说不出用途的来源，说明不知道后面要用它干什么）
open_questions  必须是数组
任务专属键      出现 limits / tag_rules / schema 之类的键 → 判 overfit
```

### R5 未决问题即停

`open_questions` 非空 ⇒ 整个 batch 停止，原样报给调用方。
允许的内容：契约自相矛盾、引用的来源不存在、判据无法判定。**不允许**用它表达「我不想做」。

### R6 执行块的读也放开

执行块可读 frame 里列出的全部 sources，不再限制「只能读 materials 一次」。

## 4. 明确不做

```
✗ 不在 frame 里写任务判据（过拟合）
✗ 不做实时查询被测系统状态（会漂，快照才可复现）
✗ 不让读块修改契约或判据
✗ 不跳过读块（缺 frame 判 contract_violation）
✗ 不做自然语言问答式澄清（未决问题走 R5 的 fail-fast）
```

## 5. 反例（必须红的）

```
F1  frame 里出现 "limits": {"F": 160}         → overfit，判红
F2  sources 为空                              → 判红
F3  sources 里某条 locator 不存在             → 判红
F4  understanding 只有 20 字                  → 判红（没读）
F5  open_questions 非空却继续执行              → contract_violation
F6  执行块没引 frame                          → contract_violation
F7  读块读 0 个 ref 文件就交 frame             → empty_recon
```

## 6. 代价与回滚

```
代价   每批多一次模型往返（30–60s）+ 毫秒级结构校验
回滚   BB6_FRAME_STAGE=0 回到旧路径；frame.json 只落在 _run/，删目录即清
```

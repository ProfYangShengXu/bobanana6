# spec：文档型交付物（document deliverable）

> 变更类型：契约 schema + 切分/判定接口
> 依据：`AGENTS.md` §0.5 SDD。提出：2026-11-26，由 CSC3170 Lec07 讲义连续四轮失败触发。
> 状态：**未实作**。

## 1. 现象（实测，不是推的）

同一个任务（一份中文讲义 markdown）连续三种失败形状：

```
第 1 轮  块 failed   fix_constraint     310s   读块反复读，不交 part 行
第 2 轮  块 failed   degrade_single_agent 663s 36 轮，每轮把整篇讲义写在回答正文里
第 3 轮  块 ok       passed             179s   ★ 什么都没留下
第 4 轮  块 ok       passed             249s   ★ 还是空的
```

第 3/4 轮的关键读数：

```
system    本块没有写权限：本块的写区为空，产物只能走答案的 rows
rows      {lecture_id, sections, chars}     ← 三个元信息，正文无处栖身
files     []                                ← 块没有写权限，写不了
trace     model/response.content 截断 2000 字符
判分      FileNotFoundError: answer.json    ← 壳从来不生成这个文件
```

结论：**bb6 的产物模型只有"行"，装不下一整篇文档。**
一份 8–15K 字符的 markdown，三条通道全堵：写区空、rows 只有元信息、判分器依赖的文件没人生成。

## 2. 核心决定

**新增第三种交付物形态：`kind: document`。**

```yaml
deliverables:
  - name: doc
    kind: document          # 默认仍然是 table（行 × 列，向后兼容）
    path: lecture.md        # 相对 workspace 的落盘路径
    min_chars: 4000         # 体量目标（软：只给指令与报告，不判死）
```

三条语义：

```
R1 写区      产出该文档的块，其写区包含 path（且只包含它）；其他块仍然没有写权限
R2 存在性    presence 判据的对象从「artifact 的行数」改为「文件存在且非空」
R3 判分输入  执行类判据拿到的答案路径 = 该文件路径（不再是壳不生成的 answer.json）
```

## 3. 行为规格

### R1 写区

`partition = deliverable:<name>` 的块，写区 = `(path,)`。
写区互斥仍然生效：两个块不能声明同一个 path。

### R2 存在性

`AUTO-<block>` 的合成规则按 kind 分派：

```
table     'doc' present with N rows        （现状）
document  'doc' present at lecture.md (N chars)
```

文件不存在或为空 ⇒ `ok=False`，**这条是 hard**（产物有无是事实，见 `reference/judgement.md` §2）。

### R3 判分输入

执行类判据的 `--answer` 参数，不再指向壳不生成的 `answer.json`，而是：

```
document  ⇒  <workspace>/<path>
table     ⇒  保持现状（调用方自己声明怎么取；这条不在本 spec 范围）
```

## 4. 反例

```
① 文档型交付物同时要求 rows  → 模型两头写，正文被拆散；文档型只认文件
② 写区给 workspace 根        → 块能改别的块的产物，写区互斥失效
③ 存在性判据放 soft          → 空文件也算成功，与第 3/4 轮的空成功同义
```

## 5. 未定

```
① 文档型交付物要不要支持多文件（一份产物多个 md）
② min_chars 超了要不要拒（现在的口径是只给指令，不判死）
③ 与 02 号节点图（material/product）怎么合并 —— product 也要有 kind
```

## 6. 不做的

```
✗ 不给块任意写权限（写区仍然按交付物划分）
✗ 不改执行类判据的语义（只改它拿到的输入路径）
✗ 不引入"模型自己声明交付成功"（存在性仍由壳查）
```

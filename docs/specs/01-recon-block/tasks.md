# tasks：读块（recon）与读自由 —— 可勾选验收

每条三样：**绿（应过）/ 红（应拒）/ 反向（不该误伤）**。全部未勾选。
核心原则：**frame 任务无关**，任何 aoci 专属判据出现在 frame 里都必须被拒绝。

## T1 参考快照

- [x] 绿 `make_refs.py --spec refs.json --out _run/ref` 按声明导出，`entry-grammar.md` 与 `aoci.meta.txt` 逐字节相同
- [x] 红 `aoci` 不在 PATH → 报「aoci 未安装」，不写空文件冒充成功
- [x] 反向 重复运行 → 覆盖而非追加

## T2 frame 通用结构

- [x] 绿 完整 frame（understanding ≥80 字 + 1 条 sources + open_questions: []）→ `FRAME_OK`
- [x] 红 `understanding` 只有 20 字 → `understanding too short`
- [x] 红 `sources: []` → `sources must not be empty`
- [x] 红 某条 source 缺 `purpose` → `source[0].purpose missing`
- [x] 红 `locator` 指向不存在的文件 → `source[0].locator does not exist`
- [x] 红 `open_questions` 不是数组 → `open_questions must be a list`
- [x] 反向 多一个 `risks` 字段 → 忽略，不判红

## T3 反过拟合（本 spec 的重点）

- [x] 红 frame 里出现 `"limits": {"F": 160}` → `overfit: limits`
- [x] 红 frame 里出现 `"tag_rules": {...}` → `overfit: tag_rules`
- [x] 红 frame 里出现 `"schema": {...}` → `overfit: schema`
- [x] 反向 `understanding` 的正文里提到「F≤160」→ **不判红**（那是它读到的内容，不是判据声明）

## T4 未决问题即停

- [x] 绿 `open_questions: []` → 进入执行阶段
- [x] 红 `open_questions: ["grammar 里 E 档只给了两档"]` → 整批停，退出码 2，不写 entries.json
- [x] 反向 字段缺失（不是空数组）→ 判红（缺字段 ≠ 没问题）

## T5 执行块必须引 frame

- [x] 绿 执行契约 `reference:` 含 `frame.json`
- [x] 红 没有 `reference:` → `contract_violation`
- [x] 反向 同时引 grammar/examples → 允许

## T6 E 字母（aoci 专属，不进 frame）

- [x] 绿 412 行文件 → 素材写 `E=L`，条目也写 L
- [x] 红 素材写 L 但条目写 T → `check_entries` 判 `E 与素材不符`
- [x] 反向 99 行 → T；101 行 → S（边界各测一次）

## T7 读自由的边界

- [x] 绿 读块读 3 个 ref + 候选摘要 → 正常完成
- [x] 红 读块读 0 个 → `empty_recon`
- [x] 反向 同一文件读 3 次 → 不判红（只记账）

## T8 回滚

- [x] 绿 `BB6_FRAME_STAGE=0` → 行为与 spec 之前一致
- [x] 反向 开关开着但 frame 校验失败 → 不许静默回退旧路径

## 交付报告必须带

```
① 每条的绿/红实际命令与输出
② 一次真 recon 的 frame.json 原文（重点看它有没有把 aoci 判据塞进来）
③ services 那 14 个文件跑一批的读数，对照上一批：E 字母错率、malformed 数
   （上一批：E 错 58/96、malformed 2/28）
```

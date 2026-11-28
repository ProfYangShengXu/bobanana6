# spec 04 —— 可选的整篇读（`read(all=true)`）

## 背景（为什么）

2026-11-26 的 34 讲批处理里，17 讲没有产物，签名全是
`exit_reason=fix_constraint` / `failed=["runtime"]`。翻 trace 看到的过程：

```
turn 6    run      heredoc 被拒（可恢复，不是死因）
turn 7-10 read     lecture.txt 分三页读，每页 200 行
turn 11   write    dump.py —— 模型自己写脚本想整篇读一遍
block/end         exit_reason=fix_constraint（形状错误，没有 candidate）
```

两件事叠在一起：

1. `read` 的一页最多 200 行（`DEFAULT_LIMIT`），11.5K 字符的原文要三次才翻完；
2. 工具结果进上下文有 4000 字符的换页门（`ToolOutputPolicy`），即使一次读全，
   也会被切成「头 800 + 尾 800」，全文落到 `_shell/`。

模型想要的其实是**一次把原文看全**，它只能用「写个脚本再跑」这种旁路 —— 而那条路
本身就撞壳的禁用规则。因此给它一条**可选**的、明确受上限约束的全量读。

## 要什么

`read` 增加一个可选参数 `all`（布尔，默认 `false`）：

```
read(path="lecture.txt", all=true)
→ {"identity": "file:lecture.txt", "total_lines": N, "total_chars": M,
   "lines": [{"line": 1, "text": "..."} , ...], "whole": true,
   "next_offset": null, "truncated": false}
```

- 回执形状与分页读**逐字一致**，只多一个 `whole: true`；调用方不需要学第二套读法。
- 那次结果**不再经过换页器**（`ToolResult.verbatim = true`）。

## 不要什么（边界）

- **不是**把默认页放大。默认仍是 200 行 / 4000 字符换页门 —— 只有模型**显式要**全量时才走这条。
- **不是**无上限。天花板 `WHOLE_MAX_CHARS = 40_000` 字符；超过就**拒**（`TextArgumentError`），
  错误里写清文件多大、上限多少、改用 `offset/limit`。
- **不是**新的读取语义：文件以外的 identity（来源 / 上游）走同一套 `line_window` 形状。
- **不允许**静默截断：超过行数上限（`MAX_LIMIT`）也拒，不返回半篇。

## 反例（必须仍然红）

```
✗ read(all=true) 读 41K 字符的文件        → 拒，且错误里有字符数与上限
✗ read(all=true) 读 >2000 行的文件        → 拒，错误里写「用 offset/limit」
✗ 不写 all 的普通 read                     → 行为逐字不变（默认 200 行、仍换页）
✗ read(all=true) 的结果被换页器切开         → 违反；verbatim 必须让它原样进上下文
```

## 与旧行为的关系

零回归：`all` 缺省时，`read_any` 走原分支，`ToolResult.verbatim` 为 `False`，
换页器照旧。`ToolSpec` 只多一个可选参数（read 的可选参数 3 个，仍在 ≤4 的上限内）。

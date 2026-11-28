# plan 04 —— 落点

## 改哪几个文件（每一处都说清为什么）

```
src/bobanana6/services/textops.py
    + WHOLE_MAX_CHARS = 40_000        上限只在这里定义（唯一数值源）
    + whole_window(text)              回执形状与 line_window 对齐，只多 whole: true

src/bobanana6/core/ports.py
    ToolSpec("read") optional=("offset","limit","all")
    ← 工具签名表在 core，模型看到的就是这一份

src/bobanana6/services/registry.py
    read_any:  raw_all → whole；走 workspace 时先按 MAX_LIMIT 读，超字符/超行数**拒**
    execute:   读完把 ToolResult.verbatim 置 true（唯一置位点）

src/bobanana6/agentloop/tools.py
    ToolResult.verbatim: bool = False   ← 新字段，默认 false ⇒ 旧路径不受影响

src/bobanana6/agentloop/loop.py
    _page_tool_result: verbatim 直接返回，不换页
```

## 开关

没有 env 开关：行为由**调用参数**决定（模型显式 `all=true` 才生效）。
理由：这是工具面能力，不是部署差异；env 开关会让"同一个契约两种行为"。

## 依赖方向

`services/` 依赖 `services/textops`；`agentloop/` 只多读一个字段，不新增对 `services/` 的依赖。
`core/ports.py` 只改一个字符串元组 —— 仍然零模型、零 import。

## 回滚

单 commit 反做即可：删 `all` 参数分支、`whole_window`、`verbatim` 字段与 loop 那两行放行。
不回滚任何判定语义（本次没有判定改动）。

## 顺序

按 SDD：`spec` → `plan` → `tasks` → 代码 → 门禁（arch_guard + 全量 pytest）→ 报告附读数。

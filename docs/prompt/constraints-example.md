# `<constraints>` 渲染样例（aoci 那单的六条）

契约写法（`constraints.checklist[]`，每条恰好三行：规则 / 正例 / 反例）：

```yaml
constraints:
  checklist:
    - rule: "每条 Entry 必须是一行：<path>[ABC E]: F:… | R:… | A:… | S:…"
      example: "demo.py[EG7T]: F:运行示例 | R:- | A:main | S:缺配置时非零退出"
      counter: "F/R/A/S 分成四行写"
    - rule: "F 不超过 160 字"
      example: "F:一句话说清这个文件对系统的职责"
      counter: "F 写 300 字并罗列全部函数名"
    - rule: "R 最多 8 项"
      example: "R:code:a.py,code:b.py"
      counter: "R 列 12 个文件"
    - rule: "C≥7 时 S 不许为空（必须给证据）"
      example: "S:默认值 3.7% 不是 4%，改约数会判错"
      counter: "S:-"
    - rule: "字段里不许出现竖线 |"
      example: "F:解析 <path> 的换行规则"
      counter: "F:支持 a|b 两种模式"
    - rule: "tags 与 path/sha256 必须从素材逐字抄"
      example: "path=.gitattributes sha256=21fa… tags=FC5T"
      counter: "把 tags 改成 FG5T 或自造 sha"
```

渲染结果（`produce.render_constraint_checklist`）：

```
<constraints>
1. 规则：每条 Entry 必须是一行：<path>[ABC E]: F:… | R:… | A:… | S:…
   正例：demo.py[EG7T]: F:运行示例 | R:- | A:main | S:缺配置时非零退出
   反例：F/R/A/S 分成四行写
...
</constraints>
```

- 位置：`<task>` 之后、`<data>` 之前，因此必然在 `<engine>` 之前。
- 契约没有 `checklist` ⇒ 整个 `<constraints>` 段不出现（`render_constraint_checklist` 返回空串）。
- 任一条缺 `example` ⇒ `ContractParseError`（`$.constraints.checklist[i].example`），启动期拒，不是 warning。

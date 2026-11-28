# tasks 04 —— 验收判据

每条都要能红。左列是判据，右列是「怎么做才算红」。

## 功能

- [ ] `read(path, all=true)` 返回全部行，且 `whole=true`、`next_offset=null`、`truncated=false`
      红：只回 200 行 / `whole` 缺失 / `truncated=true`
- [ ] `read(path, all=true)` 的结果**不被换页**（`ToolResult.verbatim=true`）
      红：结果被切成头 800 + 尾 800、或全文落进 `_shell/`
- [ ] 超过 `WHOLE_MAX_CHARS`（40,000）时**拒**，错误里带实际字符数与上限
      红：静默截到 40K / 抛裸异常没有尺寸信息
- [ ] 超过 `MAX_LIMIT`（2000 行）时**拒**，错误里写「用 offset/limit」
      红：返回前 2000 行并标 truncated
- [ ] 不传 `all` 时行为与改前逐字相同（默认 200 行、仍走换页门）
      红：默认页变大 / 默认结果开始 verbatim

## 回归

- [ ] `pytest tests/ -q` 全绿（与改前同一基线；本次不得新增失败）
- [ ] `pytest -m arch_guard` 全绿（core 仍零依赖、无出边）
- [ ] `tool_surface` 断言：read 可选参数 ≤4（现在 3 个）且与提示词菜单一致
- [ ] 真跑一讲（csc3170-lec07）产出 `lecture.md` 且过判据
      红：仍然 `exit_reason=fix_constraint`

## 反例（必须仍然红）

- [ ] 41K 字符的文件：`all=true` → 拒；分页读 → 通
- [ ] 空文件：`all=true` → 回 0 行 + `whole=true`，不报错
- [ ] 路径不存在：`all=true` → 行为与不加 `all` 一致（走 `PermissionError` 那条）

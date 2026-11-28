# AOCI 条目样例（读块用的小快照）

> 从 `docs/aoci-entries/ENTRIES.md` 摘出的 6 条，只用于照样式写 F/R/A/S。
> 完整导出的 33 条在 `ENTRIES.md`；这里刻意保持短，避免读块上下文被样例占满。

```
.gitattributes[FC5T]: F:声明 git 换行策略：文本统一 LF 检出并覆盖 autocrlf 重写，二进制自动检测不改动，保证 AOCI baseline 逐字节比对在跨平台 checkout 后仍一致 | R:code:.gitattributes | A:* text=auto eol=lf | S:baseline 按原始字节比对，任何 checkout 端换行重写都会让整棵树判为过期；二进制文件由 git 自动识别并保持原样
```

```
.gitignore[FC5T]: F:声明仓库忽略规则：排除 Python 构建产物与字节码、虚拟环境、测试与类型检查缓存、验收跑产物与日志、现场记录层及机器绑定本地配置 | R:code:.gitignore | A:acceptance/**/input/*, acceptance/**/truth/*.json, acceptance/**/_run/, out/, *.log, .bb6/ | S:验收跑的产物与每次 run 落在 workspace 的 .bb6/trace 属现场记录而非产物，均不入库；.codex/config.toml 为机器绑定配置，禁止提交
```

```
README.md[SG5T]: F: 项目自述入口：给出架构总览（模型块并行干活，判定内核零模型、确定性、可复算，含块级/装配/归因三层判据，产出可解释报告）；声明 MIT 许可与派生来源。 | R: - | A: - | S: agentloop/ 派生自 NousResearch/hermes-agent（MIT），保留上游版权文本，fork 边界见 FORK-NOTES.md；未接线项：join_truncated_parts/continuation_overlap_length 无调用方，PROGRESS_RULER 无读者
```

```
AGENTS.md[SG5T]: F:面向本仓库 coding agent 的开发指引，指明先读哪份文档、SDD 规格先行纪律、state 与消息的边界、commit 与凭据规则及拿不准时的优先级顺序 | R:code:架构设计.md,code:实现规格.md,code:FORK-NOTES.md,code:docs/constitution.md,code:docs/reference/judgement.md | A:- | S:没有规格不许改；改了设计文档要两份同步；推断结论必须标注 [待验]；文档用中文、代码与注释用英文；凭据只走 env/secrets 绝不入库
```

```
FORK-NOTES.md[SG5T]: F:Hermes agent loop 到 bobanana6 worker 的 fork 决策笔记：记录 agent 包规模、四类取舍与防御分支事故依据，附 6 份子代理索引与源码副本路径；主循环仅 1835 行，worker 场景最小内核几百行 | R:code:conversation_loop.py, code:tool_executor.py, code:turn_recovery.py, code:context_compressor.py, code:prompt_builder.py | A:_LoopState、_run_phase、_run_api_retry_loop | S:Hermes 为 MIT 许可，fork 须保留上游 LICENSE 与版权声明并在 README 注明派生；复杂度在上下文压缩（约 10332 行）与故障恢复（5561 行）子系统
```

```
LICENSE[ZG5T]: F: 声明本项目的 MIT 许可条款，版权人 ProfYangShengXu（2026），允许自由使用、修改、再分发与商用，条件是保留版权与许可声明，并按现状提供、不附任何担保。文末注明项目包含来自 Hermes Agent（NousResearch/hermes-agent，同为 MIT）的衍生代码。 | R: code:src/bobanana6/agentloop/LICENSE.hermes | A: - | S: 上游许可文本保存在 src/bobanana6/agentloop/LICENSE.hermes，引用衍生代码时须指向该路径，不要把上游声明误并入本文件正文。
```

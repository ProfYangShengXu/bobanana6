# D8c 迁移分类表（对 121 条红测的复核：真正要迁移的是 52 条）

> 2026-11-23。复核上轮 121 条红测的来源；结论：**121 不是 121 条测试迁移**。

## 0. 121 是怎么来的（先给证据）

| 状态 | P0 内容 | 全量红测 |
|---|---|---|
| A | 菜单切 8，**不清 `servable_specs`**（别名不可派发），族名仍从菜单前缀拆 | 54 |
| B | A + `tool_families()` 从**能力**现算（不是从名字拆） | 45 |
| C | B + 提示词在短菜单下**渲染成短名** | **52**（本表） |
| D | B + D4 断言改用 `specs()`（丢掉别名） | 156（>121，因为 `files.patch` 是轮内动态工具，被误判为"不在菜单"） |
| E | 菜单切 8 且**把 `servable_specs()` 也过滤成 8**，族映射在、短名渲染无 | **113**（本轮复现；上轮记 121，差异来自族映射/门实现细节，机制相同） |

**根因**：`prompt_tool_problems` 只能拿"可派发超集"（`servable_specs`）判，因为 `files.patch` 是轮内会变的；
把超集也切掉之后，提示词里的 `files.write` 等旧名全被判成"菜单里没有"，于是每一块在启动断言处被拒。
这不是 67 条测试锁错了，而是 **P0 少做了一步：短菜单下提示词必须改说短名**。做完这一步，
上轮 121 里有 **76 条一行测试都不用改**就转绿；真正需要迁移的 52 条才是本表。

## 1. 真正要迁移的 52 条（按"它保护什么"分类）

判据一句话：**删掉这条，下次有人犯同一个错，还有没有人拦得住？** 拦不住 = B，不许删。

| # | 文件 | 测试 | 类 | 它保护什么 | 处置 | 强度 |
|---|---|---|---|---|---|---|
| 1 | `tests/test_acceptance.py` | `test_a_fabricated_answer_is_only_caught_once_the_chain_reads_the_snapshot` | B | 伪造答案只有在链真的读过快照后才被抓 | 脚本客户端工具名换新；assembly / 捕捉断言逐字不变 | 不变 |
| 2 | `tests/test_acceptance.py` | `test_a_judge_command_that_breaks_at_run_time_blames_the_tool` | B | 判据命令运行期失败时归因给 tool | 客户端工具名换新；blame=tool 断言不变 | 不变 |
| 3 | `tests/test_acceptance.py` | `test_a_mixed_unit_panel_is_caught_only_once_the_task_judges_units` | B | 混单位面板由任务判定单位后被抓 | 客户端换名；单位判定断言不变 | 不变 |
| 4 | `tests/test_acceptance.py` | `test_a_source_that_does_not_label_its_unit_is_not_silently_assumed` | B | 不标单位的来源不被静默假设 | 客户端换名；不假设断言不变 | 不变 |
| 5 | `tests/test_acceptance.py` | `test_a_unit_heterogeneous_source_is_normalised_at_read_time` | B | 单位异构在读取块归一、合并块只搬运 | 客户端换名；归一口径断言不变 | 不变 |
| 6 | `tests/test_acceptance.py` | `test_smoke_tasks_are_small_and_offline_runnable` | B | 冒烟题分钟级、确定性、通过数 ≥ 基线容差 | 客户端换名；通过数判据不变 | 不变 |
| 7 | `tests/test_acceptance.py` | `test_the_declared_inputs_are_delivered_before_the_merge_block_is_asked` | B | 壳在派活前把声明输入投递进 context | 客户端换名；delivered_inputs 断言不变 | 不变 |
| 8 | `tests/test_acceptance.py` | `test_the_scripted_multi_block_run_matches_the_truth_keys` | B | 真值键覆盖：答案可判且判据在真值侧 | 客户端换名；truth keys 断言不变 | 不变 |
| 9 | `tests/test_acceptance.py` | `test_the_scripted_multi_block_run_reaches_assembly` | B | 4 块全过→装配，合并产物带自己的溯源引用 | 客户端换名；assembly / 溯源断言不变 | 不变 |
| 10 | `tests/test_check_first.py` | `test_the_declared_check_is_rendered_in_the_block_prompt` | B | 契约声明的 check 真的进入块提示 | 提示断言 `check.local`→`check`；"声明就渲染"判据不变 | 不变 |
| 11 | `tests/test_cli.py` | `test_main_runs_end_to_end_and_writes_the_reports` | B | CLI 端到端 rc=0 且写出报告 | 客户端换名；rc / 报告文件断言不变 | 不变 |
| 12 | `tests/test_command_guard.py` | `test_files_patch_is_on_the_menu_after_a_real_files_write` | B | 写过文件后"改脚本"入口才出现 | `files.patch`→`edit`；"写后才有"判据不变 | 不变 |
| 13 | `tests/test_command_guard.py` | `test_the_real_system_prompt_carries_the_script_rule` | B | 系统提示含"脚本要落成文件，改动用 X" | X 由 `files.patch` 改 `edit`；句子判据不变 | 不变 |
| 14 | `tests/test_d2_empty_write_scope.py` | `test_a_write_block_keeps_files_write_and_has_no_note` | B | 写块保留写入口且不带"没有写权限" | `files.write`→`write`；判据不变 | 不变 |
| 15 | `tests/test_d2_empty_write_scope.py` | `test_an_empty_write_region_hides_every_file_tool` | B | 空写区隐藏全部文件入口 | 断言 `read/write/edit` 不出现；判据不变 | 不变 |
| 16 | `tests/test_d2_empty_write_scope.py` | `test_the_old_advertising_is_restored_by_the_switch` | B | 环境开关恢复空写区的广告（旧行为兼容） | 短菜单下恢复 `read/write`；判据不变 | 不变 |
| 17 | `tests/test_d3_tool_preconditions.py` | `test_upstream_tools_stay_when_inputs_are_declared` | B | 声明 inputs 才有取上游的入口 | `task.upstream*`→`describe(what="inputs")`；判据不变 | 不变 |
| 18 | `tests/test_d7_prompt_hygiene.py` | `test_six_sections_stay_within_the_budget` | C | 六段之和 ≤3200（真预算） | 用实际 `render_prompt_contract(..., short=True)` 或 marker 切分算基准；阈值 3200 不变 | 不变 |
| 19 | `tests/test_d7_prompt_hygiene.py` | `test_the_tail_is_bounded` | C | delivery 散文 ≤250（真预算） | 同上；阈值 250 不变 | 不变 |
| 20 | `tests/test_files_read.py` | `test_the_existing_write_and_source_read_arms_are_unchanged` | B | write / sources.read 的回执形状逐字不变（别名派发） | 回执断言不变；`files.read in specs()` 拆成 `read in specs()` + `files.read in servable_specs()` | 不变 |
| 21 | `tests/test_formalism_menu.py` | `test_a_declared_semantics_block_still_names_them` | B | 声明 semantics 的块提示里那一段仍在 | `semantics.lookup`/`check.local`→`semantics`/`check`；判据不变 | 不变 |
| 22 | `tests/test_model.py` | `test_toolset_specs_drop_source_tool_when_unavailable` | B | 没有来源时来源入口不广告 | 断言 `read/grep` 的来源入口不在；判据不变 | 不变 |
| 23 | `tests/test_patch_edits.py` | `test_the_advertised_schema_shapes_edits_as_an_array` | B | `edit.edits` 仍是 array schema | 名换 `edit`；schema 断言不变 | 不变 |
| 24 | `tests/test_plan_input.py` | `test_a_loaded_plan_matches_the_internal_derivation` | B | 载入计划与内部推导一致 | 客户端换名；一致性断言不变 | 不变 |
| 25 | `tests/test_plan_input.py` | `test_a_loaded_plan_runs_end_to_end` | B | 载入计划端到端可跑 | 客户端换名；运行断言不变 | 不变 |
| 26 | `tests/test_readings.py` | `test_every_block_gets_a_reading_row` | B | 每块都有一行读数 | run 成功判据不变；客户端换名 | 不变 |
| 27 | `tests/test_readings.py` | `test_readings_are_off_by_default` | B | 读数默认关，摘要不出现 C6 字段 | 同上 | 不变 |
| 28 | `tests/test_readings.py` | `test_readings_record_block_and_run` | B | 开读数后块/run 字段齐全且有并发读数 | 同上 | 不变 |
| 29 | `tests/test_review.py` | `test_a_review_failure_does_not_change_the_reward` | B | review 失败不改变 reward | run 成功判据不变；客户端换名 | 不变 |
| 30 | `tests/test_review.py` | `test_review_is_off_by_default` | B | review 默认关、零调用 | 同上 | 不变 |
| 31 | `tests/test_runner.py` | `test_single_source_task_runs_end_to_end` | B | 单源任务端到端 ok / passed | 客户端换名；ok/passed 断言不变 | 不变 |
| 32 | `tests/test_runner.py` | `test_the_tool_inventory_is_what_the_consistency_check_compares_against` | B | consist 用真实工具面判定 requires，未知能力拒跑 | 别名仍在 `TOOL_NAMES`；inventory 断言不变 | 不变 |
| 33 | `tests/test_services.py` | `test_build_toolset_grants_snapshot_whenever_the_contract_declares_sources` | B | 契约声明来源就授权读（与轴名无关） | `sources.snapshot`→`read`；判据不变 | 不变 |
| 34 | `tests/test_services.py` | `test_every_subtask_axis_can_read_its_declared_sources` | B | 每个轴都能读到声明的来源 | 断言 `read` 在菜单；判据不变 | 不变 |
| 35 | `tests/test_services.py` | `test_the_write_and_execute_tools_are_not_advertised_without_a_workspace` | B | 没有工作区就不广告写/执行入口 | 断言 `write/edit/run` 不在；判据不变 | 不变 |
| 36 | `tests/test_tool_contract_scope.py` | `test_an_empty_write_region_is_stated_as_no_file_scope` | B | 空写区的描述写"没有文件写区" | `write` 描述；判据不变 | 不变 |
| 37 | `tests/test_tool_contract_scope.py` | `test_the_read_tools_state_the_real_limit_and_the_authorized_refs` | B | read 的描述带真实 limit 与授权 ref | 名换 `read`；判据不变 | 不变 |
| 38 | `tests/test_tool_contract_scope.py` | `test_the_write_tools_state_the_real_region_and_the_bytes_cap` | B | write 的描述带真实写区与字节上限 | 名换 `write`；判据不变 | 不变 |
| 39 | `tests/test_tool_face.py` | `test_a_file_written_in_turn_one_brings_files_patch_in_turn_two` | B | 本块写过文件 ⇒ 改动入口下一轮出现（现算） | `files.patch`→`edit`；判据不变 | 不变 |
| 40 | `tests/test_tool_face.py` | `test_check_hides_without_a_deliverable` | B | 不产交付物的块不广告 check | 名换 `check`；判据不变 | 不变 |
| 41 | `tests/test_tool_face.py` | `test_semantics_hides_unless_the_contract_declares_something` | B | 裸类型不给 semantics；声明 domain 才给 | 名换 `semantics`；判据不变 | 不变 |
| 42 | `tests/test_tool_face.py` | `test_the_advertised_menu_can_grow_within_a_block` | B | 块内菜单只增不改（写后 edit 出现） | `files.patch`→`edit`；只增判据不变 | 不变 |
| 43 | `tests/test_tool_face.py` | `test_the_advertised_menu_is_always_a_subset_of_what_the_registry_serves` | B | `specs()` ⊆ `servable_specs()`（注册面永远覆盖菜单） | 断言不变（短名同样必须是子集） | 不变 |
| 44 | `tests/test_tool_face.py` | `test_the_core_layer_is_always_advertised` | B | 核心层永远在：写/跑/任务/来源入口 | 常量换新名；"永远在"判据不变 | 不变 |
| 45 | `tests/test_tool_face.py` | `test_the_opening_menu_of_a_real_run_is_the_tightened_one` | B | 开局菜单收紧：有核心层与 check、无 patch、无 semantics | 换新名；"收紧"判据不变 | 不变 |
| 46 | `tests/test_traces.py` | `test_the_tools_are_advertised_to_the_downstream_block_only` | B | traces 只广告给下游块 | 断言 `read/grep` 对上游可见；判据不变 | 不变 |
| 47 | `tests/test_volume_prompt.py` | `test_deleting_a_strand_turns_its_check_red[compute-vs-write]` | B | 删掉该条 ⇒ 它的检查红、其他条仍绿 | strand 文本换短名；判据不变 | 不变 |
| 48 | `tests/test_volume_prompt.py` | `test_deleting_a_strand_turns_its_check_red[long-append]` | B | 同上 | 同上 | 不变 |
| 49 | `tests/test_volume_prompt.py` | `test_deleting_a_strand_turns_its_check_red[readback-names-files.read]` | B | 同上（回读条） | strand key 改 `readback-names-read`；检查改断言 `read` | 不变 |
| 50 | `tests/test_volume_prompt.py` | `test_the_guidance_says_long_artifacts_are_written_in_appends` | B | 长产物分次 append 并用 read 带 offset 回读尾段 | 文本名换 `read`；判据不变 | 不变 |
| 51 | `tests/test_volume_prompt.py` | `test_the_readback_rule_names_files_read` | A | 断言回读那节点名 `files.read` —— 锁的是被删掉的"来源/产物两入口"分工 | 删除；同 commit 新增 `test_the_readback_rule_names_read`（点名 `read`、且 `files.read` 不出现） | 不变 |
| 52 | `tests/test_write_target.py` | `test_the_named_tools_are_the_ones_this_block_really_has` | B | 指令点名的每个工具/参数都必须在本块工具面里 | 换新名；判据不变 | 不变 |

计数：**A 1 / B 49 / C 2**。

## 2. 另外 76 条（121 的其余部分）：测试不动，P0 修完自然绿

| # | 文件 | 测试 | 它保护什么 | 处置 |
|---|---|---|---|---|
| 1 | `tests/test_acceptance.py` | `test_a_block_that_writes_its_deliverable_directly_is_judged_and_assembled` | ★ `#47`：通道 2 写出来的交付物必须**仍然被判定器看见**。 | P0 短名渲染；测试零改动 |
| 2 | `tests/test_acceptance.py` | `test_a_failed_block_whose_artifact_is_on_disk_still_feeds_downstream` | ★★ 判定失败 ≠ 产物不存在：上游只是**信封没封好**（散文开头），产物照样给下游。 | P0 短名渲染；测试零改动 |
| 3 | `tests/test_acceptance.py` | `test_a_real_run_attributes_a_rejected_block_to_the_constraint` | ★ ②：候选被具名约束拒了 → 判定器自己声明 → 归因到 constraint。 | P0 短名渲染；测试零改动 |
| 4 | `tests/test_acceptance.py` | `test_a_real_run_attributes_an_unknown_tool_to_the_model` | ★ ②：模型叫了一个不存在的工具 → 是调用方的错，声明的是 model（不是 tool）。 | P0 短名渲染；测试零改动 |
| 5 | `tests/test_acceptance.py` | `test_a_shell_command_that_writes_into_a_frozen_path_is_caught_at_block_end` | ★ 通道 2 **不是后门**（其二）：`shell.run` 的副作用壳看不到参数 —— 由块结束时的对账兜住。 | P0 短名渲染；测试零改动 |
| 6 | `tests/test_acceptance.py` | `test_a_structurally_bad_answer_is_declared_as_the_models_failure` | ★ `#65`：真跑里最常见的失败（答案不可用）必须有 blame —— 以前是 `None`。 | P0 短名渲染；测试零改动 |
| 7 | `tests/test_acceptance.py` | `test_the_same_deliverable_through_the_answer_json_still_works` | ★ 通道 1（答案 JSON 的 `files`）一字未改 —— 同一个题、同一份内容，同样通过。 | P0 短名渲染；测试零改动 |
| 8 | `tests/test_acceptance.py` | `test_the_statement_full_text_reaches_every_block_brief` | ★★ 契约声明的题面，**全文**出现在**每个块**的上下文里。 | P0 短名渲染；测试零改动 |
| 9 | `tests/test_artifact_shape.py` | `test_a_block_whose_artifact_has_no_section_gets_nothing` | ★ fail-closed：题面里没有这个产物的标题 ⇒ 一个字都不加。 | P0 短名渲染；测试零改动 |
| 10 | `tests/test_artifact_shape.py` | `test_a_source_that_is_not_a_table_changes_nothing` | ★ 反向样：来源不是表（这里只有一份纯文本题面）⇒ 恒定前缀里一个字都不加。 | P0 短名渲染；测试零改动 |
| 11 | `tests/test_artifact_shape.py` | `test_the_block_is_handed_its_own_section_and_the_statement_loses_nothing` | （本测试本意与菜单名无关） | P0 短名渲染；测试零改动 |
| 12 | `tests/test_artifact_shape.py` | `test_the_constant_prefix_is_identical_for_the_two_blocks` | ★ 恒定前缀的定义：**每个块逐字节相同**（这正是它进 system 的前提）。 | P0 短名渲染；测试零改动 |
| 13 | `tests/test_artifact_shape.py` | `test_the_other_artifact_gets_the_other_section` | ★ 换一个产物名，切出来的就是另一节 —— 归属按块的 output 现算。 | P0 短名渲染；测试零改动 |
| 14 | `tests/test_artifact_shape.py` | `test_the_table_shape_lands_in_the_constant_prefix_not_in_the_brief` | ★ 放置纪律：全 DAG 恒定的 ⇒ 恒定前缀；**不许两边都放**。 | P0 短名渲染；测试零改动 |
| 15 | `tests/test_artifacts.py` | `test_a_run_leaves_a_per_block_git_trail_down_to_the_failed_upstream` | ★★ 规格 §3①⑥ 的端到端读数：判定失败 ≠ 产物没进 git。 | P0 短名渲染；测试零改动 |
| 16 | `tests/test_check_first.py` | `test_an_existing_target_that_fails_its_checks_is_not_skipped` | （本测试本意与菜单名无关） | P0 短名渲染；测试零改动 |
| 17 | `tests/test_check_first.py` | `test_the_switch_being_off_changes_nothing` | （本测试本意与菜单名无关） | P0 短名渲染；测试零改动 |
| 18 | `tests/test_check_local.py` | `test_a_product_that_satisfies_everything_reports_no_failure` | ★ 决定性验收：全部满足的产物 ⇒ 没有任何一条被报成失败。 | P0 短名渲染；测试零改动 |
| 19 | `tests/test_check_local.py` | `test_a_task_without_declared_constraints_still_answers_null` | ★ ④ 缺省行为不变：没有任何声明约束 ⇒ `check.local` 仍是 `null`。 | P0 短名渲染；测试零改动 |
| 20 | `tests/test_check_local.py` | `test_the_production_run_wires_check_local_and_proves_both_arms` | ★ ⑤ 两臂 + ⑥ 注入点：不满 → false/有 detail；改到满足 → true。 | P0 短名渲染；测试零改动 |
| 21 | `tests/test_ci_audits.py` | `test_the_checked_in_ratchet_matches_the_tree` | （本测试本意与菜单名无关） | P0 短名渲染；测试零改动 |
| 22 | `tests/test_ci_audits.py` | `test_the_conduction_table_is_machine_readable_and_never_invents_model_numbers` | §五④ + §五⑤：结构化输出；模型那部分**没跑就写未跑**，一个数字都不编。 | P0 短名渲染；测试零改动 |
| 23 | `tests/test_ci_audits.py` | `test_the_real_tree_has_nothing_unannotated_inside_the_enforced_scope` | ★ 真仓库读数：强制范围内 0 条未标注（范围外由棘轮看着，见下一个用例）。 | P0 短名渲染；测试零改动 |
| 24 | `tests/test_command_guard.py` | `test_the_block_keeps_going_after_a_refused_inline_script` | 走真链路：T-01 第 2 轮发 heredoc ⇒ 被拒，但第 3 轮仍在、块仍交出候选。 | P0 短名渲染；测试零改动 |
| 25 | `tests/test_commit_summary.py` | `test_a_failed_block_records_why_in_its_commit` | ★ 判失败不再留空 summary：写入判据 id + 判据自己那句话。 | P0 短名渲染；测试零改动 |
| 26 | `tests/test_constraints_told.py` | `test_without_declared_constraints_the_brief_is_byte_identical` | ★ 缺省行为不变：**没声明约束**的任务，brief 与"关掉这段注入"逐字相同。 | P0 短名渲染；测试零改动 |
| 27 | `tests/test_convert_three.py` | `test_a_command_that_mentions_nothing_real_is_not_flagged` | ★ 高精度低召回：指向不存在的路径 ⇒ 拿不准就不标。 | P0 短名渲染；测试零改动 |
| 28 | `tests/test_convert_three.py` | `test_a_failed_block_with_an_artifact_on_disk_still_records_cleanliness` | ★ ⑤ cleanliness 是**产物的属性**，不是块的成功/失败 —— 两者不许混。 | P0 短名渲染；测试零改动 |
| 29 | `tests/test_convert_three.py` | `test_cleanliness_reaches_the_next_block_brief` | ★ ⑦ 传递：下游 brief 的 `upstream[name]` 里带 cleanliness 与证据。 | P0 短名渲染；测试零改动 |
| 30 | `tests/test_convert_three.py` | `test_reading_an_authorized_source_stays_clean` | ★ 授权范围内的读（locator 所在目录）不许误伤。 | P0 短名渲染；测试零改动 |
| 31 | `tests/test_convert_three.py` | `test_reading_outside_the_authorized_locators_marks_the_artifact_tainted` | ★ ⑤ 越界读 ⇒ tainted + **给出路径**（拒了要说清，别只给一个布尔）。 | P0 短名渲染；测试零改动 |
| 32 | `tests/test_convert_three.py` | `test_reading_your_own_product_in_the_workspace_stays_clean` | ★ ⑤ 反证：读工作区里**自己的产物**不许误伤。 | P0 短名渲染；测试零改动 |
| 33 | `tests/test_convert_three.py` | `test_tainted_does_not_fail_the_block_and_does_not_stop_the_run` | ★★ ⑥ 守卫纪律：tainted 只影响**读数的可信度标记**，不参与判定。 | P0 短名渲染；测试零改动 |
| 34 | `tests/test_convert_three.py` | `test_the_constant_prefix_is_byte_identical_across_blocks_and_calls` | ★ ④ 缓存口径：恒定前缀在【不同块、同一块的不同调用】之间逐字节相同。 | P0 短名渲染；测试零改动 |
| 35 | `tests/test_criteria_told.py` | `test_the_tolerance_is_carried_verbatim` | ★ 规格常量**原样**到手：`tol` 既不被丢掉，也不被壳翻译成人话。 | P0 短名渲染；测试零改动 |
| 36 | `tests/test_d6_constraints_front.py` | `test_a_checklist_renders_before_engine` | （本测试本意与菜单名无关） | P0 短名渲染；测试零改动 |
| 37 | `tests/test_d6_constraints_front.py` | `test_a_contract_without_a_checklist_renders_nothing` | （本测试本意与菜单名无关） | P0 短名渲染；测试零改动 |
| 38 | `tests/test_e2e_chain.py` | `test_a_service_without_structured_output_is_asked_only_once` | ★ Capability negotiation is not a per-call probe: one refusal per run. | P0 短名渲染；测试零改动 |
| 39 | `tests/test_e2e_chain.py` | `test_the_chain_recovers_from_prose_and_from_a_refused_schema` | ★ The measured failure, then the two later layers, in one run. | P0 短名渲染；测试零改动 |
| 40 | `tests/test_floor.py` | `test_floor_off_writes_no_file` | （本测试本意与菜单名无关） | P0 短名渲染；测试零改动 |
| 41 | `tests/test_floor.py` | `test_floor_on_writes_keep_txt_after_a_reflection` | （本测试本意与菜单名无关） | P0 短名渲染；测试零改动 |
| 42 | `tests/test_formalism_menu.py` | `test_tool_families_reads_the_live_menu` | （本测试本意与菜单名无关） | P0 短名渲染；测试零改动 |
| 43 | `tests/test_guard_disposal.py` | `test_red_line_one_end_to_end_the_block_is_refused_by_recomputation` | ★ 端到端：编造权重的块 ⇒ 被**结果判据**（不是形状判据）判失败，且整跑不升格。 | P0 短名渲染；测试零改动 |
| 44 | `tests/test_parallel_scheduler.py` | `test_three_reads_run_in_parallel_and_the_write_starts_last` | （本测试本意与菜单名无关） | P0 短名渲染；测试零改动 |
| 45 | `tests/test_patch_edits.py` | `test_the_judge_still_sees_the_product_after_it_was_patched` | ★ 端到端：块先写、再定点改，判定器与下游读到的都是**改完的那份**。 | P0 短名渲染；测试零改动 |
| 46 | `tests/test_principles_three.py` | `test_f_a_tab_artifact_is_refused_at_block_level_and_the_run_continues` | ★★ A-f：块**直接写**出一个 TAB 的 .csv ⇒ 该块被拒收；★ 整跑**没有被判死**。 | P0 短名渲染；测试零改动 |
| 47 | `tests/test_reflection.py` | `test_a_changed_signature_allows_another_reflection` | （本测试本意与菜单名无关） | P0 短名渲染；测试零改动 |
| 48 | `tests/test_reflection.py` | `test_no_reflection_by_default` | （本测试本意与菜单名无关） | P0 短名渲染；测试零改动 |
| 49 | `tests/test_reflection.py` | `test_the_same_signature_stops_immediately` | （本测试本意与菜单名无关） | P0 短名渲染；测试零改动 |
| 50 | `tests/test_runner.py` | `test_a_declined_block_is_reported_as_declined_not_failed` | （本测试本意与菜单名无关） | P0 短名渲染；测试零改动 |
| 51 | `tests/test_runner.py` | `test_a_layered_plan_delivers_upstream_products_to_the_next_block` | （本测试本意与菜单名无关） | P0 短名渲染；测试零改动 |
| 52 | `tests/test_runner.py` | `test_a_malformed_answer_fails_the_block_without_building_a_candidate` | ★ The measured chain, end to end. | P0 短名渲染；测试零改动 |
| 53 | `tests/test_runner.py` | `test_a_withheld_candidate_says_which_check_rejected_it` | ★ "exit=degrade" is the phenomenon; the report has to name the rule. | P0 短名渲染；测试零改动 |
| 54 | `tests/test_runner.py` | `test_an_answer_that_cites_no_snapshot_fails_at_the_shape_gate` | ★ Missing ``ref`` must not be papered over with the block id. | P0 短名渲染；测试零改动 |
| 55 | `tests/test_runner.py` | `test_an_unknown_tool_is_the_callers_error_not_a_broken_tool` | ★ ②：`semantics.nope` 不是「工具坏了」——工具表就在模型的上下文里，它挑了个不存在的。 | P0 短名渲染；测试零改动 |
| 56 | `tests/test_runner.py` | `test_block_runtime_refuses_a_decline_as_a_typed_error` | （本测试本意与菜单名无关） | P0 短名渲染；测试零改动 |
| 57 | `tests/test_runner.py` | `test_loop_io_produce_declines_and_executes_and_verifies` | （本测试本意与菜单名无关） | P0 短名渲染；测试零改动 |
| 58 | `tests/test_runner.py` | `test_the_block_runtime_hands_the_ports_budget_to_the_producer` | ★ The budget arrives as a *port argument*; it must not be replaced by a field. | P0 短名渲染；测试零改动 |
| 59 | `tests/test_runner.py` | `test_two_source_task_runs_the_pipeline_and_the_merge_block` | （本测试本意与菜单名无关） | P0 短名渲染；测试零改动 |
| 60 | `tests/test_runner_parallel.py` | `test_default_parallel_is_serial_and_the_factory_is_never_called` | （本测试本意与菜单名无关） | P0 短名渲染；测试零改动 |
| 61 | `tests/test_runner_parallel.py` | `test_independent_blocks_overlap_when_parallel` | （本测试本意与菜单名无关） | P0 短名渲染；测试零改动 |
| 62 | `tests/test_runner_parallel.py` | `test_parallel_with_a_workspace_allows_reads_but_keeps_one_writer` | ★ C2：工作区并发不再整条拒 —— 读块并行，写块由单写者锁约束。 | P0 短名渲染；测试零改动 |
| 63 | `tests/test_runner_parallel.py` | `test_the_serial_control_does_not_overlap` | （本测试本意与菜单名无关） | P0 短名渲染；测试零改动 |
| 64 | `tests/test_services.py` | `test_a_judge_named_reference_reaches_the_messages_as_a_name_and_a_pointer` | ★ `#39` 的形态：判据点名的 ref 到块手上（名字 + 取法），**原文不塞进来**。 | P0 短名渲染；测试零改动 |
| 65 | `tests/test_services.py` | `test_a_refusal_is_learned_once_for_the_whole_run` | （本测试本意与菜单名无关） | P0 短名渲染；测试零改动 |
| 66 | `tests/test_services.py` | `test_a_refused_schema_does_not_swallow_other_failures` | （本测试本意与菜单名无关） | P0 短名渲染；测试零改动 |
| 67 | `tests/test_services.py` | `test_a_service_that_refuses_the_schema_degrades_instead_of_failing` | （本测试本意与菜单名无关） | P0 短名渲染；测试零改动 |
| 68 | `tests/test_services.py` | `test_the_first_call_is_free_form_and_later_calls_ask_for_the_shape` | ★ Forcing a schema on turn 1 would stop the model from ever calling a tool. | P0 短名渲染；测试零改动 |
| 69 | `tests/test_services.py` | `test_the_model_call_uses_the_declared_output_allowance` | ★ Declaring 8192 and spending 512 means the declaration has no consequence. | P0 短名渲染；测试零改动 |
| 70 | `tests/test_services.py` | `test_the_read_output_instruction_reaches_the_model` | ★ 声明必须有送达路径：读块的产出指令进 **system 的块后缀**（不是 brief）。 | P0 短名渲染；测试零改动 |
| 71 | `tests/test_services.py` | `test_the_system_prompt_is_rendered_from_the_answer_contract` | ★ `#42`: 断言**模型真正收到的那串 messages** 里带着契约的字段名与粒度。 | P0 短名渲染；测试零改动 |
| 72 | `tests/test_services.py` | `test_the_write_output_instruction_reaches_the_model` | ★ 与读块对称：写块的产出指令也进 **system 的块后缀**（不是 brief）。 | P0 短名渲染；测试零改动 |
| 73 | `tests/test_trace_record.py` | `test_a_real_run_writes_the_trace_under_the_workspace` | （本测试本意与菜单名无关） | P0 短名渲染；测试零改动 |
| 74 | `tests/test_traces.py` | `test_the_downstream_block_can_search_and_read_upstream_process` | （本测试本意与菜单名无关） | P0 短名渲染；测试零改动 |
| 75 | `tests/test_traces.py` | `test_the_grader_content_read_upstream_is_not_indexed` | ★ 硬边界端到端：上游 `cat <题目原目录>/input/checks/test_outputs.py` 的那一步， | P0 短名渲染；测试零改动 |
| 76 | `tests/test_traces.py` | `test_the_process_record_lands_in_the_product_path` | ① 存储读数：条数 + 单条大小分布 + 总大小（产品路径，不是跑测脚本侧）。 | P0 短名渲染；测试零改动 |

## 3. 三批落点（每批一个 commit，批后全量 0 failed）

| 批 | 内容 | 预期 删/迁/增 |
|---|---|---|
| 一 | P0（族映射从能力现算 + `BB6_TOOL_MENU` 开关 + 短名渲染 + 门镜像）＋ 形状类测试 | 删 1 / 迁 ~39 / 增 3 |
| 二 | 行为类（acceptance / runner / services / readings / review / cli / plan_input / volume） | 0 / ~12 / 0 |
| 三 | 默认切 `short`，旧菜单留 `legacy` 一个对照周期 | 0 / 0 / 0 |

## 4. 先钉住族映射的那条断言

`tests/test_d8c_menu.py::test_tool_families_come_from_capabilities_not_menu_names`：
同一组能力（sources / workspace / traces / deliverable / semantics），`tool_menu=short` 与 `legacy`
必须返回**同一个**族集合；且只有 sources 的块是 `{"sources","task"}`，不能因为 `read` 在菜单里就算 `files`。


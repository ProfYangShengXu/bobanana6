# D8c 54 条迁移分类表

| 文件 | 测试名 | 类别 | 现在断言什么 | 迁移后断言什么 | 判据强度 |
|---|---|---|---|---|---|
| `tests/test_acceptance.py` | `test_the_scripted_multi_block_run_reaches_assembly` | ② | 按旧工具名驱动的行为断言（脚本客户端/菜单隐藏/提示到达） | 脚本客户端改新名；assembly/report 断言原文不变 | 不变 |
| `tests/test_acceptance.py` | `test_a_mixed_unit_panel_is_caught_only_once_the_task_judges_units` | ② | 按旧工具名驱动的行为断言（脚本客户端/菜单隐藏/提示到达） | 同上；unit 判定断言不变 | 不变 |
| `tests/test_acceptance.py` | `test_a_source_that_does_not_label_its_unit_is_not_silently_assumed` | ② | 按旧工具名驱动的行为断言（脚本客户端/菜单隐藏/提示到达） | 同上；不假设单位断言不变 | 不变 |
| `tests/test_acceptance.py` | `test_a_unit_heterogeneous_source_is_normalised_at_read_time` | ② | 按旧工具名驱动的行为断言（脚本客户端/菜单隐藏/提示到达） | 同上；读时归一断言不变 | 不变 |
| `tests/test_acceptance.py` | `test_a_fabricated_answer_is_only_caught_once_the_chain_reads_the_snapshot` | ② | 按旧工具名驱动的行为断言（脚本客户端/菜单隐藏/提示到达） | 同上；fabricated 捕捉断言不变 | 不变 |
| `tests/test_acceptance.py` | `test_smoke_tasks_are_small_and_offline_runnable` | ② | 按旧工具名驱动的行为断言（脚本客户端/菜单隐藏/提示到达） | 同上；smoke 通过数断言不变 | 不变 |
| `tests/test_acceptance.py` | `test_the_scripted_multi_block_run_matches_the_truth_keys` | ② | 按旧工具名驱动的行为断言（脚本客户端/菜单隐藏/提示到达） | 同上；truth keys 断言不变 | 不变 |
| `tests/test_acceptance.py` | `test_the_declared_inputs_are_delivered_before_the_merge_block_is_asked` | ② | 按旧工具名驱动的行为断言（脚本客户端/菜单隐藏/提示到达） | 同上；delivered_inputs 断言不变 | 不变 |
| `tests/test_acceptance.py` | `test_a_judge_command_that_breaks_at_run_time_blames_the_tool` | ② | 按旧工具名驱动的行为断言（脚本客户端/菜单隐藏/提示到达） | 同上；blame=tool 断言不变 | 不变 |
| `tests/test_check_first.py` | `test_the_declared_check_is_rendered_in_the_block_prompt` | ② | 按旧工具名驱动的行为断言（脚本客户端/菜单隐藏/提示到达） | E-schema 仍出现在 write 提示里（族映射修复后） | 不变 |
| `tests/test_cli.py` | `test_main_runs_end_to_end_and_writes_the_reports` | ② | 按旧工具名驱动的行为断言（脚本客户端/菜单隐藏/提示到达） | rc=0 + 报告文件不变 | 不变 |
| `tests/test_command_guard.py` | `test_files_patch_is_on_the_menu_after_a_real_files_write` | ① | 断言旧名出现在菜单/描述/提示文本里 | 写过后菜单含 `edit`；`write` 后才有 `edit` | 不变 |
| `tests/test_command_guard.py` | `test_the_real_system_prompt_carries_the_script_rule` | ① | 断言旧名出现在菜单/描述/提示文本里 | 提示含 `write`/`run` 与「脚本要落成文件」 | 不变 |
| `tests/test_d2_empty_write_scope.py` | `test_an_empty_write_region_hides_every_file_tool` | ② | 按旧工具名驱动的行为断言（脚本客户端/菜单隐藏/提示到达） | 空写区隐藏 `read/write/edit`（新名） | 不变 |
| `tests/test_d2_empty_write_scope.py` | `test_the_old_advertising_is_restored_by_the_switch` | ② | 按旧工具名驱动的行为断言（脚本客户端/菜单隐藏/提示到达） | 开关打开时恢复 `read/write`，`edit` 仅写过文件后出现 | 不变 |
| `tests/test_d2_empty_write_scope.py` | `test_a_write_block_keeps_files_write_and_has_no_note` | ② | 按旧工具名驱动的行为断言（脚本客户端/菜单隐藏/提示到达） | 写块有 `write`、无「没有写权限」句 | 不变 |
| `tests/test_d3_tool_preconditions.py` | `test_upstream_tools_stay_when_inputs_are_declared` | ② | 按旧工具名驱动的行为断言（脚本客户端/菜单隐藏/提示到达） | 有 inputs 时 `describe(what=inputs)` 出现、无 inputs 不出现 | 不变 |
| `tests/test_d7_prompt_hygiene.py` | `test_the_tail_is_bounded` | ③ | delivery 减 render_prompt_contract（默认 files=True）后 ≤250 | 按实际 L0（files_family 跟随菜单）或 marker 切分；tail ≤250 阈值不变 | 不变 |
| `tests/test_files_read.py` | `test_the_existing_write_and_source_read_arms_are_unchanged` | ① | 断言旧名出现在菜单/描述/提示文本里 | 菜单含 `read`（不再是 `files.read`） | 不变 |
| `tests/test_model.py` | `test_toolset_specs_drop_source_tool_when_unavailable` | ① | 断言旧名出现在菜单/描述/提示文本里 | 无来源时菜单无 `read`/`grep` 的来源入口 | 不变 |
| `tests/test_patch_edits.py` | `test_the_advertised_schema_shapes_edits_as_an_array` | ① | 断言旧名出现在菜单/描述/提示文本里 | `edit.edits` 仍是 array schema | 不变 |
| `tests/test_plan_input.py` | `test_a_loaded_plan_runs_end_to_end` | ② | 按旧工具名驱动的行为断言（脚本客户端/菜单隐藏/提示到达） | loaded plan 跑通；客户端工具名迁移 | 不变 |
| `tests/test_plan_input.py` | `test_a_loaded_plan_matches_the_internal_derivation` | ② | 按旧工具名驱动的行为断言（脚本客户端/菜单隐藏/提示到达） | 与内部推导一致；客户端工具名迁移 | 不变 |
| `tests/test_readings.py` | `test_readings_are_off_by_default` | ② | 按旧工具名驱动的行为断言（脚本客户端/菜单隐藏/提示到达） | 默认关字段不变 | 不变 |
| `tests/test_readings.py` | `test_readings_record_block_and_run` | ② | 按旧工具名驱动的行为断言（脚本客户端/菜单隐藏/提示到达） | 块/run 读数不变 | 不变 |
| `tests/test_readings.py` | `test_every_block_gets_a_reading_row` | ② | 按旧工具名驱动的行为断言（脚本客户端/菜单隐藏/提示到达） | 每块有读数行不变 | 不变 |
| `tests/test_reflection.py` | `test_a_changed_signature_allows_another_reflection` | ② | 按旧工具名驱动的行为断言（脚本客户端/菜单隐藏/提示到达） | 反思前言到达模型不变 | 不变 |
| `tests/test_review.py` | `test_a_review_failure_does_not_change_the_reward` | ② | 按旧工具名驱动的行为断言（脚本客户端/菜单隐藏/提示到达） | review 不进 reward 不变 | 不变 |
| `tests/test_review.py` | `test_review_is_off_by_default` | ② | 按旧工具名驱动的行为断言（脚本客户端/菜单隐藏/提示到达） | 默认关、零调用不变 | 不变 |
| `tests/test_runner.py` | `test_single_source_task_runs_end_to_end` | ② | 按旧工具名驱动的行为断言（脚本客户端/菜单隐藏/提示到达） | ok/passed/块通过不变 | 不变 |
| `tests/test_runner.py` | `test_the_tool_inventory_is_what_the_consistency_check_compares_against` | ① | 断言旧名出现在菜单/描述/提示文本里 | `TOOL_NAMES` 含 8 新名 + 旧别名 | 不变 |
| `tests/test_services.py` | `test_build_toolset_grants_snapshot_whenever_the_contract_declares_sources` | ① | 断言旧名出现在菜单/描述/提示文本里 | 有来源时 `read` 出现 | 不变 |
| `tests/test_services.py` | `test_every_subtask_axis_can_read_its_declared_sources` | ① | 断言旧名出现在菜单/描述/提示文本里 | 各 axis 菜单含 `read` | 不变 |
| `tests/test_services.py` | `test_the_write_output_instruction_reaches_the_model` | ② | 按旧工具名驱动的行为断言（脚本客户端/菜单隐藏/提示到达） | write_instruction 到达 system 不变 | 不变 |
| `tests/test_services.py` | `test_the_write_and_execute_tools_are_not_advertised_without_a_workspace` | ① | 断言旧名出现在菜单/描述/提示文本里 | 无 workspace 时无 `write/edit/run` | 不变 |
| `tests/test_tool_contract_scope.py` | `test_the_read_tools_state_the_real_limit_and_the_authorized_refs` | ① | 断言旧名出现在菜单/描述/提示文本里 | `read` 描述含 limit 与来源名 | 不变 |
| `tests/test_tool_contract_scope.py` | `test_the_write_tools_state_the_real_region_and_the_bytes_cap` | ① | 断言旧名出现在菜单/描述/提示文本里 | `write` 描述含写区与 200000 字节 | 不变 |
| `tests/test_tool_contract_scope.py` | `test_an_empty_write_region_is_stated_as_no_file_scope` | ① | 断言旧名出现在菜单/描述/提示文本里 | 开关打开时 `write` 描述含「没有文件写区」 | 不变 |
| `tests/test_tool_face.py` | `test_the_core_layer_is_always_advertised` | ① | 断言旧名出现在菜单/描述/提示文本里 | 核心层按新名断言 | 不变 |
| `tests/test_tool_face.py` | `test_a_file_written_in_turn_one_brings_files_patch_in_turn_two` | ① | 断言旧名出现在菜单/描述/提示文本里 | 写完一轮后 `edit` 出现 | 不变 |
| `tests/test_tool_face.py` | `test_semantics_hides_unless_the_contract_declares_something` | ① | 断言旧名出现在菜单/描述/提示文本里 | `semantics` 按声明亮/灭 | 不变 |
| `tests/test_tool_face.py` | `test_check_hides_without_a_deliverable` | ① | 断言旧名出现在菜单/描述/提示文本里 | `check` 按交付物亮/灭 | 不变 |
| `tests/test_tool_face.py` | `test_the_opening_menu_of_a_real_run_is_the_tightened_one` | ① | 断言旧名出现在菜单/描述/提示文本里 | 开场菜单 = 8 个新名 | 不变 |
| `tests/test_tool_face.py` | `test_the_advertised_menu_can_grow_within_a_block` | ① | 断言旧名出现在菜单/描述/提示文本里 | 轮内增长只发生在 `edit` | 不变 |
| `tests/test_tool_face.py` | `test_the_advertised_menu_is_always_a_subset_of_what_the_registry_serves` | ① | 断言旧名出现在菜单/描述/提示文本里 | 菜单 ⊆ servable（含旧别名） | 不变 |
| `tests/test_traces.py` | `test_the_tools_are_advertised_to_the_downstream_block_only` | ① | 断言旧名出现在菜单/描述/提示文本里 | 下游菜单含 `read/grep/describe` | 不变 |
| `tests/test_volume_prompt.py` | `test_the_edited_guidance_is_delivered_in_the_system_message` | ① | 断言旧名出现在菜单/描述/提示文本里 | 三条指导用新名（`read`/`edit`/`run`），判据词逐字保留 | 不变 |
| `tests/test_volume_prompt.py` | `test_the_readback_rule_names_files_read` | ① | 断言旧名出现在菜单/描述/提示文本里 | 三条指导用新名（`read`/`edit`/`run`），判据词逐字保留 | 不变 |
| `tests/test_volume_prompt.py` | `test_the_guidance_separates_computing_from_writing` | ① | 断言旧名出现在菜单/描述/提示文本里 | 三条指导用新名（`read`/`edit`/`run`），判据词逐字保留 | 不变 |
| `tests/test_volume_prompt.py` | `test_the_guidance_says_long_artifacts_are_written_in_appends` | ① | 断言旧名出现在菜单/描述/提示文本里 | 三条指导用新名（`read`/`edit`/`run`），判据词逐字保留 | 不变 |
| `tests/test_volume_prompt.py` | `test_deleting_a_strand_turns_its_check_red[readback-names-files.read]` | ① | 断言旧名出现在菜单/描述/提示文本里 | 三条指导用新名（`read`/`edit`/`run`），判据词逐字保留 | 不变 |
| `tests/test_volume_prompt.py` | `test_deleting_a_strand_turns_its_check_red[compute-vs-write]` | ① | 断言旧名出现在菜单/描述/提示文本里 | 三条指导用新名（`read`/`edit`/`run`），判据词逐字保留 | 不变 |
| `tests/test_volume_prompt.py` | `test_deleting_a_strand_turns_its_check_red[long-append]` | ① | 断言旧名出现在菜单/描述/提示文本里 | 三条指导用新名（`read`/`edit`/`run`），判据词逐字保留 | 不变 |
| `tests/test_write_target.py` | `test_the_named_tools_are_the_ones_this_block_really_has` | ① | 断言旧名出现在菜单/描述/提示文本里 | 名字断言改新名 | 不变 |

计数：① 28 / ② 25 / ③ 1 / 合计 54

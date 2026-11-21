"""§形式主义-3：拒绝文案的**单一渲染器**（发生了什么 / 下一步 / 例子）。

同一个仓里原来有五种拒绝风格，其中四种只告诉模型"不行"，不告诉它"下一步做什么"。
这里把模型可见的那一句统一成固定三段；**错误码（`code`）一个都不改** —— 外部有代码
按 code 做分支，改文案不能改协议。

判据（任务书 §3）：
  · 5 个 code 各触发一次，模型可见文案必须同时含「下一步：」与「例子：」；
  · 「下一步」必须以动词开头、带具体对象 —— `请检查你的输入` 这类空话直接判红。
"""

from __future__ import annotations

__all__ = [
    "RENDERED_CODES",
    "RejectionTextError",
    "render_for_code",
    "render_rejection",
]

#: 走统一渲染的 code（**只**决定"模型看到的那句话怎么写"，不改变 code 本身）。
RENDERED_CODES: frozenset[str] = frozenset(
    {
        "write_outside_region",
        "frozen_path",
        "patch_old_string",
        "json_parse",
        "not_read",
        # 信封失败同族：空 / 非 JSON / 截断 / 非对象，下一步与"只发一个 JSON 对象"相同
        "empty",
        "not_json",
        "malformed_json",
        "truncated_answer",
        "not_an_object",
    }
)

#: 「下一步」允许的动词开头（任务书要求：动词开头 + 具体对象，不许"请检查"这类空话）。
_NEXT_STEP_VERBS: tuple[str, ...] = (
    "删", "移", "改", "写", "读", "调", "重", "用", "把", "先", "换", "停", "给", "在", "按", "只",
)


class RejectionTextError(ValueError):
    """「下一步」写成空话（不是动词开头 / 没有具体对象）—— 文案不合格，不许发出去。"""


def _check_next_step(next_step: str) -> None:
    text = str(next_step or "").strip()
    if len(text) < 4 or not text.startswith(_NEXT_STEP_VERBS):
        raise RejectionTextError(
            f"the next step {text!r} is not actionable: start with a verb "
            f"(one of {_NEXT_STEP_VERBS}) and name the object"
        )


def render_rejection(code: str, *, what: str, next_step: str, example: str) -> str:
    """固定三段。`code` 只用于调用方分支，不进入文案（错误码另由 feedback 带）。"""
    _check_next_step(next_step)
    body = str(example).strip() or "<minimal correct example>"
    return (
        f"发生了什么：{str(what).strip()}\n"
        f"下一步：{str(next_step).strip()}\n"
        f"例子：{body}"
    )


def render_for_code(code: str, *, problem: str, fallback: str = "") -> str:  # blame: whitelist — 缺省即"没有 fallback"
    """按 code 选模板；`fallback` 是调用方原来给的 expected（用作「例子」的底稿）。"""
    what = str(problem).strip() or code
    if code in ("write_outside_region",):
        return render_rejection(
            code,
            what=what,
            next_step="删掉或移走这些文件，或把它们写到你的写区里",
            example="files.write path='<your output>' content='...'",
        )
    if code in ("frozen_path",):
        return render_rejection(
            code,
            what=what,
            next_step="改写到你的写区里的路径，不要改这个文件",
            example="files.write path='<your output>' content='...'",
        )
    if code in ("patch_old_string",):
        return render_rejection(
            code,
            what=what,
            next_step="先用 files.read 读这一段的原文，再把 old_string 改成逐字存在的片段",
            example="files.patch path='<file>' edits=[{oldText: '<逐字原文>', newText: '<新文>'}]",
        )
    if code in ("not_read",):
        return render_rejection(
            code,
            what=what,
            next_step="先调用 sources.read 或 sources.snapshot 取到数据，再交答案",
            example="sources.read ref='<authorized source>'",
        )
    # 其余（empty / not_json / malformed_json / truncated_answer / not_an_object）
    return render_rejection(
        "json_parse",
        what=what,
        next_step="只发送一个 JSON 对象：第一个字符是 '{'，前面不要写任何说明",
        example=fallback or "<the answer contract's shape>",
    )

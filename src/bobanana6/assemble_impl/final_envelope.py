"""答案入口的一种信封：``{"final": "<json object>"}``。

模型（经某些网关）会把真正的答案 JSON 序列化成字符串，放进一个只有 ``final`` 一个键的
对象里，前面还可能带一句散文。``parse_candidate`` 要求正文首字符是 ``{``，因此整份
合法答案会被判成 ``not_json``。

本模块只做**一件事**：在进入原有 parse 之前，严格地拆这一种信封。拆包的边界写死：

1. 文本**末尾的最外层** JSON 对象，键集合**恰好**是 ``{"final"}``（多一个键都不拆）；
2. 该键的值是**字符串**，且这个字符串能被 ``json.loads`` 解析成一个**对象**；
3. 包外允许散文，但包外/包里都**不许**出现第二个 JSON 对象（有歧义就不拆）；
4. 拆出来的字符串交给**原有** ``parse_candidate`` —— 不合法就按它原本该报的错报，
   这里一个判定都不做。

``final`` **不是**答案形态：它只在这里被认一次，绝不进答案 schema。
"""

from __future__ import annotations

import json

__all__ = ["FinalEnvelopeError", "unwrap_final_envelope"]


class FinalEnvelopeError(ValueError):
    """看到了 ``{"final": ...}``，但不满足拆包条件 —— 入口据此报 ``not_json``。"""


def _last_object(text: str) -> tuple[str, int] | None:
    """The outermost JSON object that ends at the end of ``text`` (prose may precede it).

    Returns ``(chunk, start)`` or ``None``. Scans candidate ``{`` positions from right
    to left and takes the first one whose suffix parses as a JSON object; the suffix
    must run to the end of the text (trailing whitespace only), so an object in the
    middle of prose is not an envelope.
    """
    stripped = text.rstrip()
    if not stripped.endswith("}"):
        return None
    starts = [index for index, char in enumerate(stripped) if char == "{"]
    for start in reversed(starts):
        chunk = stripped[start:]
        try:
            document = json.loads(chunk)
        except (json.JSONDecodeError, TypeError):
            continue
        if isinstance(document, dict):
            return chunk, start
    return None


def unwrap_final_envelope(text: str) -> str:
    """Return the inner answer JSON when ``text`` ends with a strict final envelope.

    * no final envelope at the end -> ``text`` unchanged (the original parse decides);
    * a final envelope that violates any condition -> :class:`FinalEnvelopeError`
      (the entry reports ``not_json``; it is never silently swallowed);
    * otherwise -> the inner JSON string.
    """
    found = _last_object(text)
    if found is None:
        return text
    chunk, start = found
    try:
        document = json.loads(chunk)
    except (json.JSONDecodeError, TypeError):  # pragma: no cover — _last_object parsed it
        return text
    if set(document) != {"final"}:
        return text

    # It *looks* like the final envelope. From here on, every failure is an explicit
    # "this is not a legal final envelope", not "no envelope here".
    prefix = text[:start]
    if "{" in prefix or "}" in prefix:
        raise FinalEnvelopeError(
            "a final envelope was found, but the text before it already contains a JSON "
            "object or brace; refusing to guess which one is the answer"
        )
    inner = document["final"]
    if not isinstance(inner, str):
        raise FinalEnvelopeError(
            f'the "final" value is {type(inner).__name__}, not a JSON string; '
            "the envelope is not unwrapped"
        )
    try:
        inner_document = json.loads(inner)
    except (json.JSONDecodeError, TypeError) as exc:
        raise FinalEnvelopeError(f'the "final" value is not valid JSON: {exc}') from exc
    if not isinstance(inner_document, dict):
        raise FinalEnvelopeError(
            f'the "final" value is a JSON {type(inner_document).__name__}, not an object'
        )
    if set(inner_document) == {"final"}:
        raise FinalEnvelopeError(
            'the "final" value is itself a {"final": ...} envelope; refusing a nested envelope'
        )
    return inner

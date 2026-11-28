"""块级会话标识的进程内传播（零模型：只存一个字符串）。

为什么要单独一个模块：网关按「块」隔离上游会话，块 id 只有编排层知道，
而请求头只有适配层发得出去。中间这一跳用 contextvar，避免把签名逐层加到
`complete()` 上（那会改端口签名，牵动所有实现与替身）。
"""

from __future__ import annotations

from contextvars import ContextVar

_SESSION: ContextVar[str] = ContextVar("bb6_block_session", default="")


def current_session() -> str:
    """当前线程/任务所属的块标识；空串 = 没有开启（离线替身、单测都走这条）。"""
    return _SESSION.get()


def set_session(value: str):
    """在当前上下文里设置块标识；返回值供需要成对恢复的调用方使用。"""
    return _SESSION.set(value or "")

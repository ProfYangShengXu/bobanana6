"""An OpenAI-compatible ``LLMClient``.

Only protocol translation happens here: HTTP in, :class:`ModelResponse` out. No
judgment lives in this module -- it does not know what a good answer looks like,
it does not check constraints, and it does not decide whether a block passed.

Configuration is read from ``env`` (``BOBANANA6_BASE_URL`` / ``_API_KEY`` /
``_MODEL``, falling back to the ``OPENAI_*`` spellings). The HTTP transport is
``urllib``, which picks the proxy up from the environment on its own -- the same
rule as ``sources/``: the proxy is never cleared.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from os import environ
from typing import Any

from ..core.model import ModelResponse
from ..core.session import current_session
from .rate_limit import (
    DEFAULT_MAX_429_RETRIES,
    DEFAULT_RPM_LIMIT,
    DEFAULT_TPM_LIMIT,
    TokenRateLimiter,
)
from .tool_names import ToolNameMap

__all__ = [
    "DEFAULT_MAX_429_RETRIES",
    "DEFAULT_RPM_LIMIT",
    "DEFAULT_TIMEOUT_S",
    "DEFAULT_TPM_LIMIT",
    "PROTECTED_PAYLOAD_KEYS",
    "LLMConfigError",
    "LLMConnectionError",
    "LLMError",
    "LLMSettings",
    "OpenAICompatibleClient",
]


class LLMError(RuntimeError):
    """A model call that did not produce a usable response.

    ``status_code`` is carried because ``agentloop.errors`` classifies on it --
    an error without a status is classified as transport trouble, not as a
    request-shape problem, and the two recover differently.
    """

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class LLMConnectionError(LLMError):
    """The request never reached a server.

    Declared as the retryable network case: the vocabulary has no separate
    "connection" reason, and ``timeout`` is the one that maps to a local retry.
    """

    reason = "timeout"


class LLMConfigError(RuntimeError):
    """No usable endpoint was configured."""


#: Payload keys that describe *the call itself* rather than tuning it. A vendor
#: extension has no business replacing them: overwriting ``model`` or
#: ``messages`` would make "a model call" mean something else while still
#: returning 200, which is the most expensive kind of silence.
PROTECTED_PAYLOAD_KEYS: tuple[str, ...] = ("model", "messages")

#: Message keys that are **the shell's own bookkeeping**, not part of the chat
#: schema. ``candidate`` is the loop's "this row closes a delivered answer" marker
#: (``agentloop/loop.py::close_transcript_tail``); ``pinned`` is the compressor's
#: "keep this row at the tail" marker (``agentloop/compress.py::_pin_instruction``).
#: A strict endpoint has every right to refuse an unknown field, so the boundary
#: drops them. The shell keeps them internally -- dropping happens on the way out,
#: exactly like the tool-name translation.
INTERNAL_MESSAGE_KEYS: tuple[str, ...] = ("candidate", "pinned")

#: ★ Assistant-message fields a thinking-mode endpoint returns **and requires back
#: verbatim** on the row that carries its tool calls. Measured on a strict endpoint:
#: an assistant row with ``tool_calls`` but without the reasoning text is refused
#: with "The `reasoning_content` in the thinking mode must be passed back to the API."
#:
#: This is a *field* whitelist, never a model-name branch (a vendor that spells the
#: field differently just adds its spelling here). An endpoint that does not return
#: it gets a request with no such key -- nothing is fabricated to fill the slot.
ECHO_BACK_MESSAGE_FIELDS: tuple[str, ...] = ("reasoning_content",)

DEFAULT_TIMEOUT_S = 60.0


@dataclass(frozen=True)
class LLMSettings:
    base_url: str
    model: str
    api_key: str = ""
    #: ★ Cold starts are real: one measured service answered in 90.8s on the
    #: first request and 1.6s afterwards. The default stays at 60s -- raising it
    #: to make one slow service pass would slow down every other caller.
    timeout_s: float = DEFAULT_TIMEOUT_S
    #: Vendor extensions that are *not* part of the OpenAI request schema
    #: (``enable_thinking``, ``top_k``, ...). OpenAI-compatible servers and the
    #: OpenAI SDKs all call this ``extra_body``; it is the general escape hatch,
    #: not a per-vendor branch. It is merged last, so it also wins over
    #: ``max_tokens`` for services that spell it ``max_completion_tokens``.
    extra_body: Mapping[str, Any] = field(default_factory=dict)
    #: ★ 限速/退避的限额（§〇 的实测：滑动 60s 峰值 417,633 vs 限额 120,000）。
    #:   **从 env 读**，不硬编码：新模型 `Xing4.0-29B` 的 TPM 是 60,000，
    #:   换模型只该改数字，不该改代码。
    tpm_limit: int = DEFAULT_TPM_LIMIT  # blame: whitelist — 限额是部署配置（env 可覆盖），默认值 = 实测服务端额度
    rpm_limit: int = DEFAULT_RPM_LIMIT  # blame: whitelist — 同上
    #: 429 的有界重试次数（0 = 立刻把 429 交给 `errors.py` 的既有 RETRY_LOCAL 路径）。
    max_rate_limit_retries: int = DEFAULT_MAX_429_RETRIES  # blame: whitelist — 有界重试次数，env 可覆盖

    def __post_init__(self) -> None:
        if not self.base_url:
            raise LLMConfigError("base_url is required")
        if not self.model:
            raise LLMConfigError("model is required")
        if self.timeout_s <= 0:
            raise LLMConfigError(f"timeout_s must be > 0, got {self.timeout_s!r}")
        if self.tpm_limit <= 0:
            raise LLMConfigError(f"tpm_limit must be > 0, got {self.tpm_limit!r}")
        if self.rpm_limit <= 0:
            raise LLMConfigError(f"rpm_limit must be > 0, got {self.rpm_limit!r}")
        if self.max_rate_limit_retries < 0:
            raise LLMConfigError(
                f"max_rate_limit_retries must be >= 0, got {self.max_rate_limit_retries!r}"
            )
        clashes = sorted(set(self.extra_body) & set(PROTECTED_PAYLOAD_KEYS))
        if clashes:
            # ★ Refused, never silently dropped: a setting that is accepted and
            #   then ignored sends the caller looking in the wrong place.
            raise LLMConfigError(
                f"extra_body must not override {clashes!r}: "
                f"{list(PROTECTED_PAYLOAD_KEYS)!r} are part of the call contract, not tuning"
            )

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> LLMSettings:
        source = environ if env is None else env
        base_url = source.get("BOBANANA6_BASE_URL") or source.get("OPENAI_BASE_URL") or ""
        model = source.get("BOBANANA6_MODEL") or source.get("OPENAI_MODEL") or "gpt-4o-mini"
        api_key = source.get("BOBANANA6_API_KEY") or source.get("OPENAI_API_KEY") or ""
        if not base_url:
            raise LLMConfigError(
                "no endpoint configured: set BOBANANA6_BASE_URL (or OPENAI_BASE_URL), "
                "or run the offline path"
            )
        return cls(
            base_url=base_url,
            model=model,
            api_key=api_key,
            timeout_s=_timeout_from_env(source),
            extra_body=_extra_body_from_env(source),
            tpm_limit=_positive_int_from_env(source, "BOBANANA6_TPM_LIMIT", DEFAULT_TPM_LIMIT),
            rpm_limit=_positive_int_from_env(source, "BOBANANA6_RPM_LIMIT", DEFAULT_RPM_LIMIT),
            max_rate_limit_retries=_positive_int_from_env(
                source, "BOBANANA6_MAX_429_RETRIES", DEFAULT_MAX_429_RETRIES, minimum=0
            ),
        )

    @property
    def endpoint(self) -> str:
        return self.base_url.rstrip("/") + "/chat/completions"


def _timeout_from_env(source: Mapping[str, str]) -> float:
    raw = source.get("BOBANANA6_TIMEOUT_S")
    if raw is None or raw == "":
        return DEFAULT_TIMEOUT_S
    try:
        return float(raw)
    except ValueError as exc:
        raise LLMConfigError(f"BOBANANA6_TIMEOUT_S must be a number of seconds, got {raw!r}") from exc


def _call_timeout_s(raw: Any, default: float) -> float:
    """One call's timeout. ``None``/absent = the settings default (unchanged behaviour).

    ★ A value that is not a positive number is refused **by name** instead of
    silently falling back: a caller that thought it set a compression timeout
    must not accidentally keep the 240s global one (that was the gap).
    """
    if raw is None or raw == "":
        return default
    try:
        value = float(raw)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"timeout_s must be a number of seconds, got {raw!r}") from exc
    if value <= 0:
        raise ValueError(f"timeout_s must be > 0, got {value}")
    return value


def _positive_int_from_env(
    source: Mapping[str, str], name: str, default: int, *, minimum: int = 1  # blame: fail-closed — 省略即最小 1；0/负数一律拒
) -> int:
    """Read an integer knob from the environment; a bad value is refused, not guessed."""
    raw = source.get(name)
    if raw is None or str(raw).strip() == "":
        return default
    try:
        value = int(str(raw).strip())
    except ValueError as exc:
        raise LLMConfigError(f"{name} must be an integer, got {raw!r}") from exc
    if value < minimum:
        raise LLMConfigError(f"{name} must be >= {minimum}, got {value}")
    return value


def _extra_body_from_env(source: Mapping[str, str]) -> Mapping[str, Any]:
    raw = source.get("BOBANANA6_EXTRA_BODY")
    if raw is None or raw.strip() == "":
        return {}
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise LLMConfigError(f"BOBANANA6_EXTRA_BODY must be a JSON object: {exc}") from exc
    if not isinstance(parsed, Mapping):
        raise LLMConfigError(f"BOBANANA6_EXTRA_BODY must be a JSON object, got {type(parsed).__name__}")
    return dict(parsed)


def _wire_message(message: Mapping[str, Any], names: ToolNameMap) -> dict[str, Any]:
    """One message in wire shape: internal bookkeeping dropped, tool names translated.

    The transcript the shell keeps carries **internal** tool names, so an assistant
    row's ``tool_calls[].function.name`` has to be translated on the way out too --
    the model's own call is what that row records, and the endpoint validates the
    same pattern there.
    """
    entry = {key: value for key, value in message.items() if key not in INTERNAL_MESSAGE_KEYS}
    calls = entry.get("tool_calls")
    if entry.get("role") != "assistant" or not isinstance(calls, Sequence) or isinstance(calls, (str, bytes)):
        return entry
    rewritten: list[Any] = []
    for call in calls:
        function = call.get("function") if isinstance(call, Mapping) else None
        if isinstance(call, Mapping) and isinstance(function, Mapping):
            rewritten.append({**call, "function": {**function, "name": names.wire_any(str(function.get("name", "")))}})
        else:
            rewritten.append(call)
    entry["tool_calls"] = rewritten
    return entry


def _usage_int(value: Any) -> int:
    """A provider's usage number, or 0 -- a malformed one must not lose a good response."""
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def _error_detail(exc: urllib.error.HTTPError, limit: int = 400) -> str:
    """The service's error body, shortened. Best effort: an unreadable body is fine."""
    try:
        body = exc.read()
    except Exception:  # noqa: BLE001 - a missing body must not mask the status
        return ""
    if not body:
        return ""
    text = body.decode("utf-8", errors="replace").strip().replace("\n", " ")
    return f": {text[:limit]}"


@dataclass
class OpenAICompatibleClient:
    """``core/ports.py::LLMClient`` over the OpenAI chat-completions shape."""

    settings: LLMSettings
    opener: Any = None
    #: ★ 限速器：**显式挂上才生效**（`cli.py::build_client` / 跑测脚本）。
    #:   没有它 = 旧行为（429 立刻抛给 `errors.py`），单测与离线路径不受影响。
    limiter: TokenRateLimiter | None = None  # blame: whitelist — 省略 = 旧行为（离线替身/单测不挂限速）；真端点由 cli.build_client 显式挂上

    def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        max_tokens: int,
        **kw: Any,
    ) -> ModelResponse:
        # ★ 出站翻译：严格端点（DeepSeek 官方 / OpenAI 官方 / 多数企业网关）只接受
        #   `function.name` ∈ [a-zA-Z0-9_-]+。工具的内部名字含点号，是**壳内部**的稳定标识，
        #   不改（那会散到全仓）；在**发出去之前**换成线格式，入站再换回来。
        #   冲突（两个内部名字清洗后撞车）在这里就抛，绝不静默合并。
        names = ToolNameMap.of(
            [
                str(tool["function"].get("name", ""))
                for tool in tools
                if isinstance(tool, Mapping) and isinstance(tool.get("function"), Mapping)
            ]
        )
        payload: dict[str, Any] = {
            "model": self.settings.model,
            # ★ 消息也过边界：assistant 行里的 `tool_calls[].function.name` 是**壳内部**名字，
            #   同一条 pattern 约束同样管它；另有壳自己的记账键（`candidate`）不该上线。
            "messages": [_wire_message(message, names) for message in messages],
            "max_tokens": max_tokens,
        }
        if tools:
            payload["tools"] = names.wire_tools(tools)
        for key in ("temperature", "tool_choice", "response_format"):
            if key in kw:
                payload[key] = kw[key]
        if "tool_choice" in payload:
            payload["tool_choice"] = names.wire_tool_choice(payload["tool_choice"])
        if "response_format" in payload:
            payload["response_format"] = names.wire_response_format(payload["response_format"])
        # ★ Vendor extensions last. ``LLMSettings`` already refused to override
        #   ``model`` / ``messages``, so this can only tune the request.
        payload.update(self.settings.extra_body)

        # ★★ 缺口②：**每次调用可以有自己的超时**。压缩是"可选的后台调用"，
        # 不该沿用块内主调用的全局 timeout（失败一次就是一次 240s 的整块停顿）。
        # 只认显式 `timeout_s`；不给 = 沿用 `settings.timeout_s`（既有调用方逐字不变）。
        # 以前这个键会被 `**kw` 静默吞掉 —— 那正是"压缩无独立超时"的一半。
        call_timeout_s = _call_timeout_s(kw.get("timeout_s"), self.settings.timeout_s)
        body = json.dumps(payload).encode("utf-8")
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self.settings.api_key:
            headers["Authorization"] = f"Bearer {self.settings.api_key}"
        # ★ 网关（CU-GW-11）按「块」隔离上游会话：把当前块的标识带出去。
        #   没有就用内容兜底键 —— 空串等于不改行为（离线替身/单测/别的端点）。
        _session = current_session()
        if _session:
            headers["X-Session-Id"] = _session
        opener = self.opener if self.opener is not None else urllib.request.build_opener()
        # ★ 发前限速：滑动 60s 的 token 预算。等多久由 limiter 记账（可见读数）。
        #   每次尝试（含重试）都在 `_post` 里过这道门。
        estimate = self.limiter.estimate_for(max_tokens) if self.limiter is not None else 0
        raw = self._post(opener, body, headers, estimate, timeout_s=call_timeout_s)
        response = self._parse(raw, names)
        if self.limiter is not None:
            usage = dict(response.usage or {})
            # ★ usage 缺失/值非数字都不许污染读数、更不许把一次好响应丢掉（#124/#129）：
            #   prompt 只在端点真的报了它时才记。
            prompt = _usage_int(usage["prompt_tokens"]) if "prompt_tokens" in usage else None
            completion = _usage_int(usage["completion_tokens"]) if "completion_tokens" in usage else 0
            total = _usage_int(usage["total_tokens"]) if "total_tokens" in usage else (prompt or 0) + completion
            self.limiter.record(total, prompt_tokens=prompt, max_tokens=max_tokens)
        return response

    def _post(
        self,
        opener: Any,
        body: bytes,
        headers: Mapping[str, str],
        estimate: int,
        *,
        timeout_s: float | None = None,
    ) -> bytes:
        """POST the body; on a 429 wait out the window and retry the **same bytes**.

        ★★ 重试**不重新组装请求体**：每次都从同一份 `body` 字节重建 `Request`。
          这就是"冻结上下文"的可执行含义 —— 重开一次 prompt 就多烧一次额度，等于
          往火上浇油。有界：`max_rate_limit_retries`（默认 3），超了照旧把 429 交给
          `errors.py` 的既有路径。

        ★ `timeout_s` 是**本次调用**的超时（缺口②：压缩有独立超时）；`None` =
        沿用 `settings.timeout_s`（既有调用方逐字不变）。429 重试沿用同一个值。
        """
        call_timeout_s = self.settings.timeout_s if timeout_s is None else timeout_s
        attempts = 0
        while True:
            if self.limiter is not None:
                # ★ 每次尝试（含 429 重试）都重过 token/RPM 门并记账：重试也是发出去的
                #   请求，预算与 RPM 都该算它（只读审计 #120）。
                self.limiter.acquire(estimate)
            request = urllib.request.Request(
                self.settings.endpoint, data=body, headers=dict(headers), method="POST"
            )
            try:
                response = opener.open(request, timeout=call_timeout_s)
            except urllib.error.HTTPError as exc:
                if (
                    exc.code == 429
                    and self.limiter is not None
                    and attempts < self.settings.max_rate_limit_retries
                ):
                    attempts += 1
                    self.limiter.backoff(attempts)
                    continue
                # ★ Carry the service's own words: the status alone cannot tell
                #   "response_format is not supported" from "your key is wrong", and the
                #   caller needs that difference to negotiate a capability instead of
                #   failing hard. Bounded, and never required to succeed.
                raise LLMError(
                    f"model call failed with HTTP {exc.code}{_error_detail(exc)}",
                    status_code=int(exc.code),
                ) from exc
            except (urllib.error.URLError, OSError, ValueError) as exc:
                raise LLMConnectionError(f"model call did not reach the server: {exc}") from exc
            with response:
                status = int(getattr(response, "status", 200))
                raw = response.read()
            if status != 200:
                raise LLMError(f"model call failed with HTTP {status}", status_code=status)
            return raw

    @staticmethod
    def _parse(raw: bytes, names: ToolNameMap | None = None) -> ModelResponse:
        try:
            document = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise LLMError(f"model response is not JSON: {exc}") from exc
        if not isinstance(document, Mapping):
            raise LLMError("model response must be a JSON object")
        choices = document.get("choices")
        if not isinstance(choices, Sequence) or isinstance(choices, (str, bytes)) or not choices:
            raise LLMError("model response has no choices")
        first = choices[0]
        message = first.get("message") if isinstance(first, Mapping) else None
        if not isinstance(message, Mapping):
            raise LLMError("model response choice has no message")
        calls = message.get("tool_calls") or ()
        if not isinstance(calls, Sequence) or isinstance(calls, (str, bytes)):
            raise LLMError("tool_calls must be a list")
        # ★ 入站翻译：模型回的是线格式（`semantics_lookup`），壳内部只认 `semantics.lookup`。
        #   查**同一张表的反向** —— 只还原我们自己改过的名字，模型编的名字原样放行
        #   （交给既有的 unknown tool 路径，不在这里猜）。
        restored = names.internal_calls(calls) if names is not None else tuple(dict(call) for call in calls)
        usage = document.get("usage")
        # ★ 端点要求带回去的字段，原文捞出来交给循环存进它建的那条 assistant 行。
        #   端点没给 ⇒ 空映射 ⇒ 出站一个键都不加（宽松端点读数一字不变）。
        carry_back = {name: message[name] for name in ECHO_BACK_MESSAGE_FIELDS if name in message}
        return ModelResponse(
            text=str(message.get("content") or ""),
            tool_calls=restored,
            usage=dict(usage) if isinstance(usage, Mapping) else {},
            carry_back=carry_back,
        )

"""D4: a tool named in the system prompt must be in this block's menu.

The assertion is a hard startup failure with a machine code and the two sets;
a warning-only implementation is the counterexample (the reverse check).
"""

from __future__ import annotations

import pytest

from bobanana6.assemble_impl.arrival import (
    PromptToolError,
    check_prompt_tools,
    prompt_tool_problems,
)


def test_a_named_tool_missing_from_the_menu_is_named() -> None:
    problems = prompt_tool_problems("use `files.write` then `sources.read`", {"sources.read"})
    assert problems == ("files.write",)


def test_a_fully_covered_prompt_has_no_problem() -> None:
    assert prompt_tool_problems("use `files.write` and `sources.read`", {"files.write", "sources.read"}) == ()


def test_startup_fails_with_a_code_and_both_sets() -> None:
    with pytest.raises(PromptToolError) as caught:
        check_prompt_tools("please call `files.write`", {"files.read"})
    error = caught.value
    assert error.code == "prompt_names_missing_tool"
    assert error.missing == ("files.write",)
    assert error.menu == ("files.read",)


def test_old_dotted_names_are_scanned_too() -> None:
    assert prompt_tool_problems("call files.patch now", {"files.write"}) == ("files.patch",)


def test_prose_words_are_not_tools() -> None:
    # bare English verbs without a tool-call shape must not trip the assertion
    assert prompt_tool_problems("read the file, run the test, write a report", {"files.write"}) == ()

"""§形式主义⑦：计划没声明成本 ⇒ 派生保守估算，不整体判死；显式非法值仍失败。"""

from __future__ import annotations

from dataclasses import replace

from tests.test_assemble import (
    contract,
    good_bundle,
    good_context,
    good_plan,
    pieces,
    provenances,
)

from bobanana6.core.assemble import check_assembly, derive_costs
from bobanana6.core.model import PlanCosts


def _check(plan):
    return check_assembly(
        plan, contract(), good_bundle(), pieces(), good_context(), provenance=provenances()
    )


def test_a_plan_without_costs_fails_assembly_before_the_default() -> None:
    result = _check(replace(good_plan(), costs=None))
    assert "merge_cost" in result.codes()


def test_derived_costs_let_the_assembly_pass() -> None:
    plan = replace(good_plan(), costs=None)
    result = _check(replace(plan, costs=derive_costs(plan)))
    assert result.passed, result.codes()


def test_an_explicit_nonpositive_execution_cost_still_fails() -> None:
    result = _check(replace(good_plan(), costs=PlanCosts(merge=1.0, execute=0.0)))
    assert "merge_cost" in result.codes()
    assert any("must be > 0" in violation.detail for violation in result.violations)

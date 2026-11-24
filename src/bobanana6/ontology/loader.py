"""Load an ontology *file* into :class:`bobanana6.core.model.Ontology`.

This is the environment side of the ontology: it reads YAML, checks the file's
*structure* against ``schemas/ontology.schema.json``, and constructs the frozen
data objects ``core/`` consumes. It deliberately does **not** decide whether the
ontology is self-consistent -- dangling concept references, unit conflicts and
definition versions belong to ``core/ontology.py`` (AGENTS.md §1.5: the two are
named alike on purpose and must not merge).

Every failure names the file, the JSON path inside it, and which rule rejected
it, so a bad ontology is repairable without guessing (AGENTS.md §5.2).
"""

from __future__ import annotations

import json
import os
import warnings
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator

from ..core.model import Concept, Definition, Ontology, Relation, Unit

__all__ = ["SCHEMA_PATH", "OntologyLoadError", "load_ontology", "load_ontology_file"]

SCHEMA_PATH = Path(__file__).resolve().parent / "schemas" / "ontology.schema.json"


class OntologyLoadError(ValueError):
    """A load failure that says *where* the file went wrong and *which rule* caught it."""


#: 契约目录里没写 ontology.yaml 时用的兜底本体。
#:
#: 为什么要兜底：本体是**可选的额外语义**，不是跑题的前提。缺了它就直接报
#: `OntologyLoadError` 会让一整道题零点几秒内中止，而调用方看到的是「跑完了、没产物」——
#: 归因成本极高（实测：一次任务白跑，事后才从 artifacts 的 stdout 里挖出根因）。
#: 兜底本体只声明一个占位概念，判定照常走；`domain: unspecified` 会跟着报告一起出现，
#: 所以「这题没写本体」是可追溯的，不是静默降级。
DEFAULT_ONTOLOGY_TEXT = """\
domain: unspecified
version: "0"
concepts:
  record: {label: 未声明本体的记录, kind: entity}
"""

#: 设成 1 就恢复严格模式（缺本体仍然报错）。给「本体是题目一部分」的场景用。
STRICT_ENV = "BB6_ONTOLOGY_STRICT"


def _strict() -> bool:
    return os.environ.get(STRICT_ENV, "").strip().lower() in {"1", "true", "yes", "on"}


def _schema() -> dict[str, Any]:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def _validate(data: Any, source: str) -> None:
    validator = Draft202012Validator(_schema())
    errors = sorted(validator.iter_errors(data), key=lambda error: list(error.absolute_path))
    if not errors:
        return
    first = errors[0]
    raise OntologyLoadError(f"{source}:{first.json_path}: {first.message} (rule: {first.validator})")


def _parse(text: str, source: str) -> Any:
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:  # malformed YAML: report the mark
        mark = getattr(exc, "problem_mark", None)
        where = f"{mark.line + 1}:{mark.column + 1}" if mark is not None else "<unknown>"
        problem = getattr(exc, "problem", None) or str(exc).strip()
        raise OntologyLoadError(f"{source}:{where}: YAML parse error: {problem}") from exc
    if data is None:
        raise OntologyLoadError(f"{source}: the ontology file is empty")
    return data


def _concepts(data: Mapping[str, Any], domain: str) -> dict[str, Concept]:
    concepts: dict[str, Concept] = {}
    for key in sorted(data["concepts"]):
        raw = data["concepts"][key]
        try:
            concepts[key] = Concept(
                id=key,
                label=raw["label"],
                kind=raw["kind"],
                domain=raw.get("domain", domain),
                parent=raw.get("parent"),
                aliases=tuple(raw.get("aliases", ())),
            )
        except ValueError as exc:
            raise OntologyLoadError(f"{key}: invalid concept: {exc} (rule: concept)") from exc
    return concepts


def _units(data: Mapping[str, Any], source: str) -> dict[str, Unit]:
    units: dict[str, Unit] = {}
    for key in sorted(data.get("units", {})):
        raw = data["units"][key]
        concept_id = raw.get("concept_id", key)
        try:
            units[key] = Unit(concept_id=concept_id, symbol=raw["symbol"], scale=float(raw["scale"]), base=raw["base"])
        except ValueError as exc:
            raise OntologyLoadError(f"{source}:$.units['{key}']: invalid unit: {exc} (rule: unit)") from exc
    return units


def _check_concept_references(data: Mapping[str, Any], units: Mapping[str, Unit], source: str) -> None:
    """A concept may name a ``unit`` / ``code_system``; a dangling name must not vanish.

    The model has no per-concept field for these, so the loader is their only
    reader -- which is exactly why it refuses an unresolvable name instead of
    dropping it silently.
    """
    symbols = {unit.symbol for unit in units.values()}
    systems = set(data.get("code_systems", {}))
    for key in sorted(data["concepts"]):
        raw = data["concepts"][key]
        unit_name = raw.get("unit")
        if unit_name is not None and unit_name not in symbols:
            raise OntologyLoadError(
                f"{source}:$.concepts['{key}'].unit: unit {unit_name!r} is not defined in `units` (rule: reference)"
            )
        system_name = raw.get("code_system")
        if system_name is not None and system_name not in systems:
            raise OntologyLoadError(
                f"{source}:$.concepts['{key}'].code_system: code system {system_name!r} is not defined in "
                "`code_systems` (rule: reference)"
            )


def _definitions(data: Mapping[str, Any], source: str) -> dict[str, Definition]:
    definitions: dict[str, Definition] = {}
    for key in sorted(data.get("definitions", {})):
        raw = data["definitions"][key]
        concept_id = raw.get("concept_id", key)
        try:
            definitions[key] = Definition(
                concept_id=concept_id,
                version=raw["version"],
                text=raw["text"],
                formula=raw.get("formula"),
                edge_cases=tuple(raw.get("edge_cases", ())),
            )
        except ValueError as exc:
            raise OntologyLoadError(f"{source}:$.definitions['{key}']: invalid definition: {exc} (rule: definition)") from exc
    return definitions


def _pins(data: Mapping[str, Any], source: str) -> dict[str, str]:
    """★ A02 后半: 本体可以显式声明「哪个口径版本是规范口径」。

    只在声明指向一个真实存在的版本时才收下 —— 指向不存在的版本会让判定"看起来有 pin
    其实没有"，比不声明更糟。
    """
    raw = data.get("pins", {}) or {}
    if not isinstance(raw, Mapping):
        raise OntologyLoadError(f"{source}:$.pins: must be an object of concept -> version")
    known = {(definition.concept_id, definition.version) for definition in _definitions(data, source).values()}
    pins: dict[str, str] = {}
    for concept, version in raw.items():
        if not isinstance(version, str) or (str(concept), version) not in known:
            raise OntologyLoadError(
                f"{source}:$.pins['{concept}']: {version!r} names no declared definition of that concept"
            )
        pins[str(concept)] = version
    return pins


def _relations(data: Mapping[str, Any], source: str) -> tuple[Relation, ...]:
    relations: list[Relation] = []
    for index, raw in enumerate(data.get("relations", ())):
        try:
            relations.append(Relation(src=raw["src"], dst=raw["dst"], kind=raw["kind"], cardinality=raw["cardinality"]))
        except ValueError as exc:
            raise OntologyLoadError(f"{source}:$.relations[{index}]: invalid relation: {exc} (rule: relation)") from exc
    return tuple(relations)


def load_ontology(text: str, *, source: str = "<string>") -> Ontology:
    """Parse + structurally validate an ontology document. The result is *not* frozen.

    Freezing before workers start is a separate, explicit step: call
    ``Ontology.freeze()`` (``core/split.py::semantics_frozen`` checks it).
    """
    data = _parse(text, source)
    _validate(data, source)

    domain = data["domain"]
    concepts = _concepts(data, domain)
    units = _units(data, source)
    _check_concept_references(data, units, source)
    return Ontology(
        domain=domain,
        version=data["version"],
        concepts=concepts,
        definitions=_definitions(data, source),
        pins=_pins(data, source),
        units=units,
        relations=_relations(data, source),
        code_systems={key: tuple(value) for key, value in data.get("code_systems", {}).items()},
        calendar=dict(data.get("calendar", {})),
    )


def load_ontology_file(path: str | Path) -> Ontology:
    file = Path(path)
    try:
        text = file.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        if _strict():
            raise OntologyLoadError(f"{file}: cannot read the ontology file: {exc}") from exc
        warnings.warn(
            f"{file} 不存在，改用兜底本体（domain=unspecified）。"
            f"要恢复严格模式：设 {STRICT_ENV}=1",
            RuntimeWarning,
            stacklevel=2,
        )
        return load_ontology(DEFAULT_ONTOLOGY_TEXT, source=f"{file} (default ontology)")
    except OSError as exc:
        # 文件存在但读不了（权限/坏盘/编码）是**真故障**，不许被兜底吞掉
        raise OntologyLoadError(f"{file}: cannot read the ontology file: {exc}") from exc
    return load_ontology(text, source=str(file))

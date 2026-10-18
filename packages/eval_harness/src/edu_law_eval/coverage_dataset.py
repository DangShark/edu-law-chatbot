"""Source-bound diagnostic annotations, isolated from query-time verification."""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from edu_law_eval.saved_contexts import sha256


class CalibrationModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class CalibrationSource(CalibrationModel):
    markdown_path: str
    markdown_sha256: str
    canonical_path: str
    canonical_sha256: str


class CalibrationUnit(CalibrationModel):
    document_id: str
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    text: str
    text_sha256: str
    canonical_page: int = Field(ge=1)
    article: str


class CalibrationCase(CalibrationModel):
    case_id: str
    family_id: str
    variant: Literal["COMPLETE", "COMPLETE_WITH_DISTRACTOR", "MISSING_FIRST", "MISSING_SECOND"]
    question: str = Field(min_length=1)
    requirement: str = Field(min_length=1)
    document_ids: list[str] = Field(min_length=1, max_length=1)
    source_ids: list[str] = Field(min_length=1)
    required_source_ids: list[str] = Field(min_length=2, max_length=2)
    expected_supported: bool
    rationale: str = Field(min_length=1)


class CoverageDataset(CalibrationModel):
    protocol: Literal["independent-coverage-calibration-v1"]
    review_status: Literal["SOURCE_CHECKED_BY_AGENT_NOT_HUMAN_REVIEWED"]
    sources: dict[str, CalibrationSource]
    units: dict[str, CalibrationUnit]
    cases: list[CalibrationCase]
    limitations: list[str]
    source_review_notes: list[str]


def load_coverage_dataset(root: Path, path: Path) -> CoverageDataset:
    root, path = root.resolve(), path.resolve()
    if not path.is_relative_to(root):
        raise ValueError("Calibration input must stay in repository")
    data = CoverageDataset.model_validate_json(path.read_text(encoding="utf-8"))
    ids = {"vnu_qd_3079_2010", "vnu_qd_5115_2014", "vnu_qd_3626_2022"}
    if set(data.sources) != ids:
        raise ValueError("Calibration needs exactly three logical sources")
    texts = {}
    for doc, source in data.sources.items():
        markdown, canonical = [
            (root / p).resolve() for p in (source.markdown_path, source.canonical_path)
        ]
        if (
            markdown != root / f"data/interim_markdown/documents/{doc}.md"
            or not canonical.is_relative_to(root / "data/main_data/canonical")
        ):
            raise ValueError("Invalid source path")
        if (
            sha256(markdown) != source.markdown_sha256
            or sha256(canonical) != source.canonical_sha256
        ):
            raise ValueError("Source hash changed")
        texts[doc] = markdown.read_text(encoding="utf-8")
        if f'document_id: "{doc}"' not in texts[doc]:
            raise ValueError("Source document mismatch")
        if (
            f'canonical_path: "{source.canonical_path}"' not in texts[doc]
            or f'canonical_sha256: "{source.canonical_sha256}"' not in texts[doc]
        ):
            raise ValueError("Canonical source binding mismatch")
    import hashlib

    for unit in data.units.values():
        if unit.document_id not in texts:
            raise ValueError("Unknown unit source")
        text = texts[unit.document_id]
        if (
            not 0 <= unit.start < unit.end <= len(text)
            or text[unit.start : unit.end] != unit.text
            or hashlib.sha256(unit.text.encode()).hexdigest() != unit.text_sha256
        ):
            raise ValueError("Excerpt not intact source text")
        pages = list(re.finditer(r"<!-- PAGE: (\d+);", text[: unit.start]))
        articles = list(re.finditer(r"^#### (Điều [^\n]+)", text[: unit.start], re.M))
        if (
            not pages
            or not articles
            or (int(pages[-1][1]) != unit.canonical_page or articles[-1][1] != unit.article)
        ):
            raise ValueError("Excerpt provenance mismatch")
    families: dict[str, list[CalibrationCase]] = {}
    for case in data.cases:
        families.setdefault(case.family_id, []).append(case)
        if (
            len(set(case.source_ids)) != len(case.source_ids)
            or len(set(case.required_source_ids)) != 2
            or not set((*case.source_ids, *case.required_source_ids)) <= data.units.keys()
            or any(
                data.units[i].document_id not in case.document_ids
                for i in (*case.source_ids, *case.required_source_ids)
            )
            or case.expected_supported != (set(case.required_source_ids) <= set(case.source_ids))
        ):
            raise ValueError("Invalid control labels/ownership")
    expected_variants = {"COMPLETE", "COMPLETE_WITH_DISTRACTOR", "MISSING_FIRST", "MISSING_SECOND"}
    if (
        len(data.cases) != 48
        or len({c.case_id for c in data.cases}) != 48
        or len(families) != 12
        or Counter(c.document_ids[0] for c in data.cases) != dict.fromkeys(ids, 16)
    ):
        raise ValueError("Calibration must have48 unique controls/12 families/16 per source")
    for family in families.values():
        if (
            len(family) != 4
            or {c.variant for c in family} != expected_variants
            or sum(c.expected_supported for c in family) != 2
            or len(
                {
                    (c.question, c.requirement, tuple(c.required_source_ids), tuple(c.document_ids))
                    for c in family
                }
            )
            != 1
        ):
            raise ValueError("Inconsistent control family")
    return data

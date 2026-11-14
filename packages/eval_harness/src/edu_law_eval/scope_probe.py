"""F28.2 measurement of the regulation-scope step alone (no answer, no judge).

Scores the scope :func:`question_scope.analyze_question` gives a question against a gold set of
regulations, for the measured regex path (``scope=None``) and for the regex + Qwen extraction
path. The probe set is locked by sha256 before the code change; the gate was declared before
the measurement (``tasks/plan.md`` F28.2).
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.question_scope import (
    DOCUMENTS,
    ScopeExtraction,
    ScopeExtractionStatus,
    analyze_question,
    document_for_admission,
    unresolved_scope_cues,
)

# Locked probe sets: file name -> (sha256, G1 minimum exact), each declared before measuring.
PROBE_SETS: Mapping[str, tuple[str, int]] = {
    # F28.2 (13/11/2026): first measurement, 53 cases.
    "scope-probe-v1.json": ("49aec2a0b433d98f3a798da628bcb6d490c2d5d3bd37b1d20204f1ab1e47398c", 48),
    # F28.2f (13/11/2026): written and locked before the F28.2g fix, 42 cases.
    "scope-probe-v2.json": ("27ac7e2dd3ca4ba1d2fe439af5bdd4d0df4f8d43572397d36588bac1a49a80a9", 38),
    # F28.2j (13/11/2026): written and locked before the FULL_V1 prompt, 43 cases.
    "scope-probe-v3.json": ("f9ebf60c4b43a0c7c0da04208dad2f06daaa7ecfd1359486861d5c1b104a15d9", 39),
    # F28.3 (13/11/2026): written and locked before FULL_V2 and the collective rule, 40 cases.
    "scope-probe-v4.json": ("11698abb15200eb3ac0c6ff0c50e4799a11cb1d089fd665670d9764a0120e10b", 36),
}
PROBE_SHA256 = PROBE_SETS["scope-probe-v1.json"][0]
GATE_PROBE_MIN_EXACT = PROBE_SETS["scope-probe-v1.json"][1]
GATE_PROBE_MAX_REGRESSIONS = 1
GATE_DEVELOPMENT_MIN_EXACT = 243


@dataclass(frozen=True)
class ScopeCase:
    case_id: str
    category: str
    question: str
    expected: tuple[str, ...]


class Extractor(Protocol):
    async def extract(self, question: str) -> ScopeExtraction: ...


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_probe_cases(path: Path, *, sha256: str | None = None) -> tuple[ScopeCase, ...]:
    """A registered probe set (or an explicit sha256); other bytes are refused."""
    locked = sha256 or PROBE_SETS.get(path.name, ("", 0))[0]
    if _sha256(path) != locked:
        raise ValueError("scope probe set does not match its locked sha256")
    payload = json.loads(path.read_text(encoding="utf-8"))
    documents: Mapping[str, str] = payload["documents"]
    return tuple(
        ScopeCase(case["probeId"], case["category"], case["question"],
                  tuple(sorted(documents[code] for code in case["expected"])))
        for case in payload["cases"]
    )


def load_development_cases(path: Path) -> tuple[ScopeCase, ...]:
    """v2.3 cases that carry gold documents; out-of-scope cases have none."""
    cases = json.loads(path.read_text(encoding="utf-8"))
    return tuple(
        ScopeCase(case["caseId"], case["reasoning"]["type"], case["question"],
                  tuple(sorted(case["reasoning"]["documents"])))
        for case in cases
        if case["reasoning"]["type"] != "OUT_OF_SCOPE" and case["reasoning"].get("documents")
    )


def _verdict(got: Iterable[str], expected: Sequence[str]) -> str:
    got_set, gold = set(got), set(expected)
    if got_set == gold:
        return "EXACT"
    return "SUPERSET" if gold < got_set else "MISSES_GOLD"


def score_row(case: ScopeCase, scope: ScopeExtraction | None) -> dict[str, Any]:
    got = analyze_question(case.question, QuestionContext(), scope).document_ids
    row: dict[str, Any] = {
        "caseId": case.case_id, "category": case.category, "expected": list(case.expected),
        "documentIds": sorted(got), "verdict": _verdict(got, case.expected),
    }
    if scope is not None:
        row["extraction"] = {
            "status": scope.status.value, "cues": list(scope.cues),
            "namedDocuments": list(scope.named_documents),
            "admissionYears": list(scope.admission_years),
            "rejected": scope.rejected, "rejections": list(scope.rejections),
            "fallbackCause": scope.fallback_cause,
        }
    return row


def regex_rows(cases: Sequence[ScopeCase]) -> list[dict[str, Any]]:
    """The measured regex path; no call."""
    return [score_row(case, None) for case in cases]


async def extraction_rows(cases: Sequence[ScopeCase], extractor: Extractor
                          ) -> list[dict[str, Any]]:
    """Regex + extraction; the extractor itself decides whether a case needs a call."""
    return [score_row(case, await extractor.extract(case.question)) for case in cases]


def summary(rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    by_category: dict[str, Counter[str]] = {}
    for row in rows:
        by_category.setdefault(row["category"], Counter())[row["verdict"]] += 1
    statuses = Counter(row["extraction"]["status"] for row in rows if "extraction" in row)
    return {
        "cases": len(rows),
        "exact": sum(row["verdict"] == "EXACT" for row in rows),
        "verdicts": dict(Counter(row["verdict"] for row in rows)),
        "byCategory": {key: dict(value) for key, value in sorted(by_category.items())},
        "extractionStatus": dict(statuses),
    }


def regressions(before: Sequence[dict[str, Any]], after: Sequence[dict[str, Any]]) -> list[str]:
    """Cases exact before and not exact after."""
    exact_before = {row["caseId"] for row in before if row["verdict"] == "EXACT"}
    return [row["caseId"] for row in after
            if row["caseId"] in exact_before and row["verdict"] != "EXACT"]


def gate(probe_regex: Sequence[dict[str, Any]], probe_new: Sequence[dict[str, Any]],
         development_new: Sequence[dict[str, Any]],
         *, probe_min_exact: int = GATE_PROBE_MIN_EXACT) -> dict[str, Any]:
    probe_exact = sum(row["verdict"] == "EXACT" for row in probe_new)
    lost = regressions(probe_regex, probe_new)
    development_exact = sum(row["verdict"] == "EXACT" for row in development_new)
    checks = {
        "G1_probeExact": {"value": probe_exact, "of": len(probe_new), "min": probe_min_exact,
                          "pass": probe_exact >= probe_min_exact},
        "G2_probeRegressions": {"value": lost, "max": GATE_PROBE_MAX_REGRESSIONS,
                                "pass": len(lost) <= GATE_PROBE_MAX_REGRESSIONS},
        "G3_developmentExact": {"value": development_exact, "of": len(development_new),
                                "min": GATE_DEVELOPMENT_MIN_EXACT,
                                "pass": development_exact >= GATE_DEVELOPMENT_MIN_EXACT},
    }
    return {"checks": checks, "pass": all(check["pass"] for check in checks.values())}


def triggered(cases: Sequence[ScopeCase]) -> int:
    """How many cases would make an extraction call (an upper bound before repairs)."""
    return sum(bool(unresolved_scope_cues(case.question)) for case in cases)


def write_report(output: Path, name: str, rows: Sequence[dict[str, Any]],
                 extra: Mapping[str, Any] | None = None) -> dict[str, Any]:
    output.mkdir(parents=True, exist_ok=True)
    with (output / f"{name}.jsonl").open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    report = {**summary(rows), **(extra or {})}
    (output / f"{name}.summary.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


async def run_scope_measurement(
    root: Path, probe_path: Path, development_path: Path, output: Path, *,
    qwen_cap: int, base_environment: Mapping[str, str],
    prompt: str = "HELPER_V1", always: bool = False,
) -> dict[str, Any]:
    """F28.2c: regex vs regex + Qwen extraction on the probe set and on v2.3, then the gate.

    The extractor runs on the served planner role (as ``runtime`` builds it) behind the shared
    Qwen call cap of the capability harness; a reached cap stops the run without a gate."""
    from edu_law_rag.providers.query_factory import build_query_providers, runtime_deep_thinking
    from edu_law_rag.providers.workflow import AsyncChatAdapter
    from edu_law_rag.workflow.scope_extraction import ScopeExtractor

    from edu_law_eval.capability.adaptive_adapter import (
        CallCounter,
        cap_providers,
        research_environment,
    )

    probe = load_probe_cases(probe_path)
    development = load_development_cases(development_path)
    environment = research_environment(base_environment)
    output.mkdir(parents=True, exist_ok=True)
    counter = CallCounter(qwen_cap, output / "qwen-calls.jsonl")
    probe_regex = regex_rows(probe)
    development_regex = regex_rows(development)
    with build_query_providers(environment, development_deep_thinking=runtime_deep_thinking(
            environment)) as providers:
        extractor = ScopeExtractor(AsyncChatAdapter(cap_providers(providers, counter).planner),
                                   prompt, always=always)
        probe_new = await extraction_rows(probe, extractor)
        development_new = await extraction_rows(development, extractor)
    inputs = {"prompt": prompt, "always": always, "probeSha256": _sha256(probe_path),
              "developmentSha256": _sha256(development_path),
              "qwenCalls": counter.calls, "qwenCap": qwen_cap}
    reports = {
        "probeRegex": write_report(output, "probe-regex", probe_regex),
        "probeExtraction": write_report(output, "probe-extraction", probe_new),
        "developmentRegex": write_report(output, "development-regex", development_regex),
        "developmentExtraction": write_report(output, "development-extraction",
                                              development_new),
    }
    result = {**inputs, "reports": reports,
              "probeRegressions": regressions(probe_regex, probe_new),
              "developmentRegressions": regressions(development_regex, development_new),
              "gate": gate(probe_regex, probe_new, development_new,
                           probe_min_exact=PROBE_SETS[probe_path.name][1])}
    (output / "gate.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                                      encoding="utf-8")
    return result


class Proposer(Protocol):
    async def propose(self, question: str) -> Any: ...


def qwen_only_documents(named: Sequence[str], years: Sequence[int],
                        study_years: Sequence[int] = ()) -> tuple[str, ...]:
    """F28.2i/j: the scope from the model's mentions alone, no regex. The precedence, the
    admission-year table (F22.1) and the study-period rule (a student studying only in
    2010–2013 is under 3079/2010) are the same code rules as the served path."""
    if named:
        return tuple(document for document in DOCUMENTS if document in set(named))
    applicable = {document_for_admission(year) for year in years} - {None}
    if applicable:
        return tuple(document for document in DOCUMENTS if document in applicable)
    if study_years and all(2010 <= year < 2014 for year in study_years):
        return (DOCUMENTS[0],)
    return DOCUMENTS


async def qwen_only_rows(
    cases: Sequence[ScopeCase], proposer: Proposer,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]],
           list[dict[str, Any]]]:
    """One call per case; the same output scored four ways: Qwen alone raw, Qwen alone after
    the quote checks, regex + Qwen gated (the call is used only when a cue is left, QWEN_V1)
    and regex + Qwen always (the call is used for every question, QWEN_ALWAYS_V1)."""
    from edu_law_rag.providers.chat import ProviderRequestError, ProviderResponseError
    from edu_law_rag.retrieval.bookrag.planner import FALLBACK_CODES
    from edu_law_rag.workflow.scope_extraction import (
        ERROR,
        mentioned_documents,
        validated_extraction,
    )

    raw_rows: list[dict[str, Any]] = []
    checked_rows: list[dict[str, Any]] = []
    hybrid_rows: list[dict[str, Any]] = []
    always_rows: list[dict[str, Any]] = []
    for case in cases:
        failure: str | None = None
        try:
            payload = await proposer.propose(case.question)
        except ProviderResponseError as exc:
            if exc.code not in FALLBACK_CODES and str(exc) != ERROR:
                raise
            payload, failure = None, "INVALID_OUTPUT"
        except ProviderRequestError:
            payload, failure = None, "PROVIDER_FAILED"
        raw: tuple[str, ...]
        checked: tuple[str, ...]
        cues = unresolved_scope_cues(case.question)
        scope: ScopeExtraction
        if payload is None:
            raw = checked = DOCUMENTS
            mentions: dict[str, Any] = {"failure": failure}
            rejections: list[str] = []
            scope = ScopeExtraction(ScopeExtractionStatus.FALLBACK, cues=cues)
        else:
            raw = qwen_only_documents(*mentioned_documents(payload))
            validated = validated_extraction(payload, case.question, cues)
            checked = qwen_only_documents(validated.named_documents, validated.admission_years,
                                          validated.study_years)
            mentions = payload.model_dump(by_alias=True)
            rejections = list(validated.rejections)
            scope = validated
        always = analyze_question(case.question, QuestionContext(), scope).document_ids
        if not cues:
            scope = ScopeExtraction(ScopeExtractionStatus.NOT_NEEDED)
        hybrid = analyze_question(case.question, QuestionContext(), scope).document_ids
        for rows, got in ((raw_rows, raw), (checked_rows, checked), (hybrid_rows, hybrid),
                          (always_rows, always)):
            rows.append({"caseId": case.case_id, "category": case.category,
                         "expected": list(case.expected), "documentIds": sorted(got),
                         "verdict": _verdict(got, case.expected), "mentions": mentions,
                         "rejections": rejections})
    return raw_rows, checked_rows, hybrid_rows, always_rows


async def run_qwen_only_measurement(
    probe_paths: Sequence[Path], output: Path, *, qwen_cap: int,
    base_environment: Mapping[str, str], development_path: Path | None = None,
    role: str = "planner", prompt: str = "HELPER_V1",
) -> dict[str, Any]:
    """F28.2i experiment (user 13/11/2026): Qwen alone decides the scope; nothing is served."""
    from edu_law_rag.providers.query_factory import build_query_providers, runtime_deep_thinking
    from edu_law_rag.providers.workflow import AsyncChatAdapter
    from edu_law_rag.workflow.scope_extraction import ScopeExtractor

    from edu_law_eval.capability.adaptive_adapter import (
        CallCounter,
        cap_providers,
        research_environment,
    )

    paths: dict[str, Path] = {path.stem: path for path in probe_paths}
    sets = {name: load_probe_cases(path) for name, path in paths.items()}
    if development_path is not None:
        paths["development"] = development_path
        sets["development"] = load_development_cases(development_path)
    environment = research_environment(base_environment)
    output.mkdir(parents=True, exist_ok=True)
    counter = CallCounter(qwen_cap, output / "qwen-calls.jsonl")
    reports: dict[str, Any] = {}
    with build_query_providers(environment, development_deep_thinking=runtime_deep_thinking(
            environment)) as providers:
        if role not in ("planner", "deep"):
            raise ValueError("role must be planner (no thinking) or deep")
        extractor = ScopeExtractor(
            AsyncChatAdapter(getattr(cap_providers(providers, counter), role)), prompt)
        for name, cases in sets.items():
            raw, checked, hybrid, always = await qwen_only_rows(cases, extractor)
            regex = regex_rows(cases)
            reports[name] = {
                "qwenOnlyRaw": write_report(output, f"{name}-qwen-only-raw", raw),
                "qwenOnlyChecked": write_report(output, f"{name}-qwen-only-checked", checked),
                "regexPlusQwen": write_report(output, f"{name}-regex-plus-qwen", hybrid),
                "regexPlusQwenAlways": write_report(
                    output, f"{name}-regex-plus-qwen-always", always),
                "regex": summary(regex),
                "regressionsVsRegex": {"raw": regressions(regex, raw),
                                       "checked": regressions(regex, checked),
                                       "regexPlusQwen": regressions(regex, hybrid),
                                       "regexPlusQwenAlways": regressions(regex, always)},
            }
    result = {"qwenCalls": counter.calls, "qwenCap": qwen_cap, "role": role,
              "prompt": prompt, "reports": reports,
              "inputs": {name: _sha256(path) for name, path in paths.items()}}
    (output / "qwen-only.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


__all__ = [
    "PROBE_SETS",
    "PROBE_SHA256",
    "ScopeCase",
    "ScopeExtractionStatus",
    "extraction_rows",
    "gate",
    "load_development_cases",
    "load_probe_cases",
    "regex_rows",
    "qwen_only_documents",
    "qwen_only_rows",
    "regressions",
    "run_qwen_only_measurement",
    "run_scope_measurement",
    "summary",
    "triggered",
    "write_report",
]

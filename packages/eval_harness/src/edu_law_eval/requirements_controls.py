"""Frozen offline verifier controls and bounded, non-selective live replay.

These draft/label fixtures never enter the online planner or generator. The
planner sees only question, raw caller input and selected sources.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from edu_law_rag.providers.chat import ProviderRequestError, ProviderResponseError
from edu_law_rag.providers.diagnostics import provider_failure_code
from edu_law_rag.providers.workflow import AsyncJsonChatProvider, FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.sources import CitationMetadata, SourceResolver
from edu_law_rag.workflow.answer_requirements import RequirementPlanner
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.grounded import (
    GroundedDraft,
    GroundedGenerator,
    QuestionPart,
    SourceLookup,
)
from edu_law_rag.workflow.verification import CitationVerifier

from edu_law_eval.answer_judge import JudgeInput
from edu_law_eval.calibration_freeze import _file, _hash, _output

_CODE = (
    "packages/rag_engine/src/edu_law_rag/workflow/answer_requirements.py",
    "packages/rag_engine/src/edu_law_rag/workflow/verification.py",
    "packages/rag_engine/src/edu_law_rag/workflow/structured.py",
    "packages/eval_harness/src/edu_law_eval/requirements_controls.py",
)


class ControlSources:
    """Explicit test-only overlay; no synthetic document is added to the corpus."""

    def __init__(self, canonical: SourceLookup, fixtures: tuple[CitationMetadata, ...] = ()):
        self.canonical = canonical
        self.fixtures = {item.node_id: item for item in fixtures}
        if len(self.fixtures) != len(fixtures):
            raise ValueError("Duplicate control fixture")

    def resolve(self, node_id: str) -> CitationMetadata:
        if node_id in self.fixtures:
            return self.fixtures[node_id]
        return self.canonical.resolve(node_id)

    def selected(self, item: Evidence) -> CitationMetadata:
        if item.node_id in self.fixtures or not isinstance(self.canonical, SourceResolver):
            return self.resolve(item.node_id)
        if item.covered_node_ids:
            return self.canonical.resolve_group(item.node_id, item.covered_node_ids)
        return self.canonical.resolve(item.node_id)


async def prepare_requirement_controls(
    *,
    repository_root: Path,
    recipe_path: Path,
    output_path: Path,
    sources: SourceLookup,
) -> dict[str, Any]:
    """Compile authored offline controls through the production draft parser only."""
    root = repository_root.resolve()
    recipe = _file(root, recipe_path)
    path = output_path.resolve()
    if not path.is_relative_to(root / "tmp") or path.exists():
        raise ValueError("New control input must be under tmp, never overwrite")
    rows = json.loads(recipe.read_text(encoding="utf8"))
    cases, origins = [], {recipe.relative_to(root).as_posix(): _hash(recipe)}
    for row in rows:
        packet = _file(root, root / row["inputPath"])
        origins[packet.relative_to(root).as_posix()] = _hash(packet)
        item = next(
            JudgeInput.model_validate(value)
            for value in json.loads(packet.read_text(encoding="utf8"))
            if value["caseId"] == row["inputCaseId"]
        )
        evidence = tuple(
            Evidence(
                node_id=e.node_id,
                document_id=e.document_id,
                text=e.text,
                covered_node_ids=e.covered_node_ids,
                hierarchy_path=sources.resolve(e.node_id).hierarchy_path,
                page_start=sources.resolve(e.node_id).canonical_page_start,
                page_end=sources.resolve(e.node_id).canonical_page_end,
                score=1,
                retrieval_methods=(RetrievalMethod.LEXICAL,),
            )
            for e in item.gold_evidence
        )
        claims = [
            {
                "text": c["text"],
                "references": [
                    {"evidenceId": f"E{i}", "nodeId": evidence[i - 1].node_id}
                    for i in c["evidenceIndices"]
                ],
            }
            for c in row["claims"]
        ]
        content = json.dumps(
            {"sections": [{"questionId": "Q1", "status": "ANSWERED", "claims": claims}]},
            ensure_ascii=False,
        )
        context = QuestionContext.model_validate(item.context)
        draft = await GroundedGenerator(
            FakeJsonChatProvider(model="offline", responses=[content]), sources
        ).generate(item.question, context, evidence)
        cases.append(
            {
                "caseId": row["caseId"],
                "question": item.question,
                "context": context.model_dump(mode="json"),
                "evidence": [e.model_dump(mode="json") for e in evidence],
                "draft": draft.model_dump(mode="json"),
                "expectedStatus": row["expectedStatus"],
                "questionParts": [{"questionId": "Q1", "question": item.question}],
                "requiredDocumentIds": [],
                "sourceReviewNote": row["sourceReviewNote"],
            }
        )
    value = {"cases": cases, "origins": origins, "providerCalls": 0}
    _cases(value, sources)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
    return value


def _cases(value: dict[str, Any], sources: SourceLookup) -> None:
    rows = value["cases"]
    if len(rows) != 8 or len({row["caseId"] for row in rows}) != 8:
        raise ValueError("Controls require exactly eight distinct cases")
    for row in rows:
        QuestionContext.model_validate(row["context"])
        GroundedDraft.model_validate(row["draft"])
        for part in row["questionParts"]:
            QuestionPart.model_validate(part)
        if row["expectedStatus"] not in ("PASS", "FAIL"):
            raise ValueError("Control verdict must be frozen PASS/FAIL")
        for raw in row["evidence"]:
            item = Evidence.model_validate(raw)
            source = sources.selected(item) if isinstance(sources, ControlSources) else (
                sources.resolve(item.node_id))
            if source.document_id != item.document_id or item.text not in source.excerpt:
                raise ValueError("Control selected source differs from canonical lookup")


def freeze_requirement_controls(
    *,
    repository_root: Path,
    original_path: Path,
    fresh_path: Path,
    output_dir: Path,
    sources: SourceLookup,
) -> dict[str, Any]:
    root = repository_root.resolve()
    output = _output(root, output_dir)
    inputs = [_file(root, path) for path in (original_path, fresh_path)]
    batches = [json.loads(path.read_text(encoding="utf8")) for path in inputs]
    for batch in batches:
        _cases(batch, sources)
    if {row["caseId"] for row in batches[0]["cases"]} & {
        row["caseId"] for row in batches[1]["cases"]
    }:
        raise ValueError("Fresh controls cannot reuse case IDs")
    hashes = {path.relative_to(root).as_posix(): _hash(path) for path in inputs}
    hashes.update({name: _hash(root / name) for name in _CODE})
    for batch in batches:
        for relative, expected in batch.get("origins", {}).items():
            if _hash(_file(root, root / relative)) != expected:
                raise ValueError("Control preparation origin drift")
            hashes[relative] = expected
    for batch in batches:
        for row in batch["cases"]:
            for item in row["evidence"]:
                metadata = sources.resolve(item["node_id"])
                path = root / metadata.canonical_path
                if path.is_file():
                    hashes[path.relative_to(root).as_posix()] = _hash(_file(root, path))
    for name in ("clean-tree-v1-1.json", "clean-graph-v5.json", "entity-tree-mapping-v5.json"):
        path = root / "data/processed" / name
        if path.is_file():
            hashes[path.relative_to(root).as_posix()] = _hash(path)
    lookups = {
        node: sources.resolve(node).model_dump(mode="json")
        for batch in batches
        for row in batch["cases"]
        for node in {
            *(item["node_id"] for item in row["evidence"]),
            *(c["node_id"] for c in row["draft"]["citations"]),
        }
    }
    manifest: dict[str, Any] = {
        "profile": "FROZEN_REQUIREMENTS_V1",
        "status": "FROZEN",
        "maxCallsPerBatch": 40,
        "maxAttemptsPerRole": 2,
        "wholeCaseRetry": False,
        "hashes": hashes,
        "sourceLookup": lookups,
        "files": {},
        "providerCalls": 0,
    }
    output.mkdir(parents=True, exist_ok=False)
    for name, path in zip(("original.json", "fresh.json"), inputs, strict=True):
        with (output / name).open("x", encoding="utf8") as stream:
            stream.write(path.read_text(encoding="utf8"))
        manifest["files"][name] = _hash(output / name)
    with (output / "manifest.json").open("x", encoding="utf8") as stream:
        json.dump(manifest, stream, ensure_ascii=False, indent=2)
    return manifest


def validate_requirement_controls(
    root: Path, frozen_dir: Path, sources: SourceLookup
) -> dict[str, Any]:
    root = root.resolve()
    manifest: dict[str, Any] = json.loads(
        _file(root, frozen_dir / "manifest.json").read_text(encoding="utf8"))
    if manifest["profile"] != "FROZEN_REQUIREMENTS_V1" or manifest["maxCallsPerBatch"] != 40:
        raise ValueError("Control profile drift")
    for name, expected in manifest["hashes"].items():
        if _hash(_file(root, root / name)) != expected:
            raise ValueError("Control input/code/source hash drift")
    for name, expected in manifest["files"].items():
        if _hash(_file(root, frozen_dir / name)) != expected:
            raise ValueError("Frozen control hash drift")
        _cases(json.loads((frozen_dir / name).read_text(encoding="utf8")), sources)
    if any(
        sources.resolve(node).model_dump(mode="json") != expected
        for node, expected in manifest["sourceLookup"].items()
    ):
        raise ValueError("Control source lookup drift")
    return manifest


class ControlJournal:
    def __init__(self, provider: AsyncJsonChatProvider, path: Path):
        if path.exists():
            raise ValueError("Control journal exists")
        self.provider, self.path = provider, path
        self.model = provider.model
        self.calls = 0

    def append(self, row: dict[str, Any]) -> None:
        import os

        with self.path.open("a", encoding="utf8") as stream:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
            stream.flush()
            os.fsync(stream.fileno())

    async def complete_json(self, messages: Any) -> str:
        if self.calls >= 40:
            raise ProviderRequestError("CONTROL_BUDGET_EXHAUSTED")
        self.calls += 1
        call = self.calls
        self.append(
            {
                "event": "START",
                "call": call,
                "messages": [m.model_dump(mode="json") for m in messages],
            }
        )
        outcome: dict[str, Any] = {"status": "INTERRUPTED_OR_UNEXPECTED_FAILURE"}
        try:
            text = await self.provider.complete_json(messages)
            outcome = {"status": "RESPONSE", "responseText": text}
            return text
        except (ProviderRequestError, ProviderResponseError) as error:
            outcome = {"status": "ERROR", "errorCode": provider_failure_code(error)}
            raise
        finally:
            self.append({"event": "FINISH", "call": call, **outcome})


async def run_requirement_controls(
    *,
    repository_root: Path,
    frozen_dir: Path,
    output_dir: Path,
    provider: AsyncJsonChatProvider,
    sources: SourceLookup,
    batch: str,
    confirm_live_api: bool = False,
    previous_report_path: Path | None = None,
) -> dict[str, Any]:
    if not confirm_live_api or batch not in ("original", "fresh"):
        raise ValueError("Explicit confirmation and a known batch are required")
    manifest = validate_requirement_controls(repository_root, frozen_dir, sources)
    if batch == "fresh":
        if previous_report_path is None:
            raise ValueError("Fresh controls require the original batch PASS receipt")
        previous = json.loads(
            _file(repository_root.resolve(), previous_report_path).read_text(encoding="utf8")
        )
        if (
            previous.get("gate") != "PASS"
            or previous.get("batch") != "original"
            or previous.get("frozenManifestSha256") != _hash(frozen_dir / "manifest.json")
            or previous.get("providerCalls", 41) > 40
        ):
            raise ValueError("Original control gate is not PASS for this freeze")
    output = _output(repository_root.resolve(), output_dir)
    cases = json.loads((frozen_dir / f"{batch}.json").read_text(encoding="utf8"))["cases"]
    receipt = frozen_dir / f'{batch}-run.jsonl'
    # Exclusive per-freeze reservation prevents a different output directory
    # from resetting this approved batch's budget after interruption/failure.
    with receipt.open('x', encoding='utf8') as stream:
        json.dump({'event': 'START', 'outputPath': output.relative_to(
            repository_root.resolve()).as_posix(), 'batch': batch,
            'frozenManifestSha256': _hash(frozen_dir / 'manifest.json')}, stream)
        stream.write('\n')
    output.mkdir(parents=True, exist_ok=False)
    journal = ControlJournal(provider, output / "attempts.jsonl")
    rows = [
        {"caseId": item["caseId"], "expectedStatus": item["expectedStatus"], "status": "NOT_RUN"}
        for item in cases
    ]
    try:
        for row, case in zip(rows, cases, strict=True):
            context = QuestionContext.model_validate(case["context"])
            evidence = tuple(Evidence.model_validate(item) for item in case["evidence"])
            parts = tuple(QuestionPart.model_validate(item) for item in case["questionParts"])
            try:
                ledger = await RequirementPlanner(journal).plan(
                    case["question"],
                    context,
                    tuple(
                        {
                            "evidenceId": f"E{i}",
                            "nodeId": item.node_id,
                            "documentId": item.document_id,
                            "excerpt": item.text,
                        }
                        for i, item in enumerate(evidence, 1)
                    ),
                    question_parts=parts,
                )
                row["requirements"] = ledger.model_dump(mode="json", by_alias=True)
                result = await CitationVerifier(
                    journal, sources, frozen_requirement_review=True
                ).verify(
                    case["question"],
                    context,
                    evidence,
                    GroundedDraft.model_validate(case["draft"]),
                    question_parts=parts,
                    required_document_ids=tuple(case["requiredDocumentIds"]),
                    requirements=ledger,
                    caller_context=context,
                )
                row.update(
                    status="MEASURED",
                    result=result.model_dump(mode="json"),
                    matchesExpected=result.status.value == case["expectedStatus"],
                )
            except (ProviderRequestError, ProviderResponseError) as error:
                row.update(status="ERROR", errorCode=provider_failure_code(error))
                break
            with (output / f"{row['caseId']}.json").open("x", encoding="utf8") as stream:
                json.dump(row, stream, ensure_ascii=False, indent=2)
            print(
                json.dumps(
                    {k: row[k] for k in ("caseId", "status", "matchesExpected")}, ensure_ascii=False
                ),
                flush=True,
            )
    finally:
        gate = (
            "INCOMPLETE"
            if any(row["status"] != "MEASURED" for row in rows)
            else ("PASS" if all(row["matchesExpected"] for row in rows) else "FAIL")
        )
        report = {
            "gate": gate,
            "batch": batch,
            "totalCount": 8,
            "providerCalls": journal.calls,
            "maxProviderCalls": 40,
            "cases": rows,
            "frozenManifestSha256": hashlib.sha256(
                (frozen_dir / "manifest.json").read_bytes()
            ).hexdigest(),
            "profile": manifest["profile"],
            "legalCertification": False,
        }
        with (output / "report.json").open("x", encoding="utf8") as stream:
            json.dump(report, stream, ensure_ascii=False, indent=2)
        with receipt.open('a', encoding='utf8') as stream:
            json.dump({'event': 'FINISH', 'gate': gate, 'providerCalls': journal.calls,
                       'reportSha256': _hash(output / 'report.json')}, stream)
            stream.write('\n')
    return report

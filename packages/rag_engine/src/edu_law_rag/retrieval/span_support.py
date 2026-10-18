"""Strict source references; source text is reconstructed locally, never by the model.

Spans annotate complete inputs. They are not retrieval or citation units, and
reference validation establishes provenance rather than semantic sufficiency.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from edu_law_rag.providers.chat import ChatMessage, ProviderRequestError, ProviderResponseError
from edu_law_rag.providers.output_schema import output_schema
from edu_law_rag.providers.telemetry import measure_stage
from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.retrieval.requirement_support import (
    PLAN_PROMPT,
    SUPPORT_PROMPT,
    RequirementPlan,
    RequirementPlanner,
    RuleRequirement,
    SupportAssessment,
    SupportDecision,
    SupportProof,
    SupportResult,
    SupportSelector,
    select_support,
)

SPAN_PLAN_PROMPT = PLAN_PROMPT.replace(
    "mỗi mục có query và questionAnchor.\n"
    "questionAnchor là đoạn liên tục nguyên văn câu hỏi xác định ý cần căn cứ.",
    "mỗi mục có query và questionSpanIds (1-8 ID khác nhau trong questionSpans).\n"
    "Chọn các ID chứa ý cần căn cứ; không xuất questionAnchor hoặc chép lại text.",
)
SPAN_SUPPORT_PROMPT = (
    SUPPORT_PROMPT.replace("proofs [{evidenceId,quote}]", "proofs [{evidenceId,spanIds}]")
    .replace(
        "quote là20-300 ký tự liên tục nguyên văn trong evidence text, giữ dấu/khoảng trắng.\n"
        "Phải quote đúng điều kiện thực sự hỗ trợ requirement, không chỉ từ khóa trùng.",
        "Mỗi evidence được chia thành spans liên tiếp bảo toàn TOÀN BỘ text. Đọc các spans theo\n"
        "thứ tự để hiểu toàn quy định, không coi một span là toàn căn cứ. Mỗi proof có spanIds\n"
        "(1-8 ID khác nhau thuộc evidenceId), chọn các spans chứa điều kiện và ngoại lệ "
        "cần thiết.\n"
        "Mỗi evidenceId chỉ một proof trong mỗi assessment; gộp spans trong spanIds.\n"
        "Không xuất quote.\n"
        "Code lấy nguyên văn theo ID, không chỉ dùng từ khóa trùng.",
    )
    .replace("Phải quote", "Phải chọn span")
    .replace("thiếu quote", "thiếu span")
)


@dataclass(frozen=True)
class SourceSpan:
    span_id: str
    start: int
    end: int
    text: str

    def payload(self) -> dict[str, Any]:
        return {"spanId": self.span_id, "start": self.start, "end": self.end, "text": self.text}


def source_spans(text: str, owner: str) -> tuple[SourceSpan, ...]:
    """Balanced <=300-codepoint partitions, preserving whitespace and tiny tails."""
    if not text:
        return ()
    count = (len(text) + 299) // 300
    return tuple(
        SourceSpan(
            f"{owner}:S{i + 1:03d}",
            i * len(text) // count,
            (i + 1) * len(text) // count,
            text[i * len(text) // count : (i + 1) * len(text) // count],
        )
        for i in range(count)
    )


class SpanRuleDraft(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    query: str = Field(min_length=1, max_length=400)
    questionSpanIds: list[str] = Field(min_length=1, max_length=8)


class SpanRequirementDraft(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    category: Literal["SINGLE_HOP", "MULTI_HOP", "GLOBAL_AGGREGATION"]
    entities: list[str] = Field(max_length=8)
    requirements: list[SpanRuleDraft] = Field(min_length=1, max_length=4)


class SpanRequirementPlan(RequirementPlan):
    questionSpanReferences: list[list[str]]


class SpanProof(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    evidenceId: str
    spanIds: list[str] = Field(min_length=1, max_length=8)


class SpanAssessment(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    requirementIndex: int = Field(ge=0, le=3)
    documentId: str
    status: Literal["SUPPORTED", "MISSING"]
    qualificationsChecked: bool
    proofs: list[SpanProof] = Field(max_length=12)


class SpanDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    assessments: list[SpanAssessment] = Field(min_length=1, max_length=12)


def parse_span_plan(content: str, question: str) -> SpanRequirementPlan:
    draft = SpanRequirementDraft.model_validate_json(content)
    spans = {s.span_id: s for s in source_spans(question, "Q")}
    requirements: list[RuleRequirement] = []
    for item in draft.requirements:
        ids = item.questionSpanIds
        if not item.query.strip() or len(set(ids)) != len(ids) or not set(ids) <= spans.keys():
            raise ValueError("Invalid question span references/query")
        requirements.append(RuleRequirement(query=item.query, questionAnchor=spans[ids[0]].text))
    if len({r.query for r in requirements}) != len(requirements):
        raise ValueError("Duplicate requirement queries")
    return SpanRequirementPlan(
        category=draft.category,
        entities=draft.entities,
        requirements=requirements,
        subqueries=[r.query for r in requirements],
        questionSpanReferences=[r.questionSpanIds for r in draft.requirements],
    )


class SpanRequirementPlanner(RequirementPlanner):
    async def plan(self, question: str) -> RequirementPlan:
        spans = source_spans(question, "Q")
        schema = SpanRequirementDraft.model_json_schema()
        schema["$defs"]["SpanRuleDraft"]["properties"]["questionSpanIds"]["items"]["enum"] = [
            s.span_id for s in spans
        ]
        messages = [
            ChatMessage(role="system", content=SPAN_PLAN_PROMPT),
            ChatMessage(
                role="user",
                content=json.dumps(
                    {"question": question, "questionSpans": [s.payload() for s in spans]},
                    ensure_ascii=False,
                ),
            ),
        ]
        with output_schema(schema), measure_stage("requirement_planning"):
            content = await self.provider.complete_json(messages)
        try:
            return parse_span_plan(content, question)
        except ValueError as exc:
            raise ProviderResponseError("Span planner returned invalid schema/references") from exc


def select_span_support(
    evidence: tuple[Evidence, ...],
    plan: RequirementPlan,
    documents: tuple[str, ...],
    value: dict[str, Any],
) -> SupportResult:
    try:
        decision = SpanDecision.model_validate(value)
        spans = {
            s.span_id: (f"E{i:03d}", s.text)
            for i, item in enumerate(evidence, 1)
            for s in source_spans(item.text, f"E{i:03d}")
        }
        assessments = []
        resolved_quotes: dict[str, str] = {}
        for assessment in decision.assessments:
            proofs = []
            for proof in assessment.proofs:
                if len(set(proof.spanIds)) != len(proof.spanIds):
                    raise ValueError("Duplicate span references")
                for span_id in proof.spanIds:
                    source = spans.get(span_id)
                    if source is None or source[0] != proof.evidenceId:
                        raise ValueError("Unknown span or wrong evidence owner")
                    resolved_quotes[span_id] = source[1]
                # Legacy guard validates units, not annotations. Retain all
                # resolved spans separately while giving it one proof per unit.
                proofs.append(
                    SupportProof(
                        evidenceId=proof.evidenceId, quote=resolved_quotes[proof.spanIds[0]]
                    )
                )
            assessments.append(
                SupportAssessment(**assessment.model_dump(exclude={"proofs"}), proofs=proofs)
            )
        local = SupportDecision(assessments=assessments).model_dump()
    except ValueError:
        return SupportResult(evidence, "INVALID_SUPPORT", {"spanReferences": value})
    result = select_support(evidence, plan, documents, local)
    return SupportResult(
        result.evidence,
        result.status,
        {
            **result.decision,
            "spanReferences": decision.model_dump(),
            "resolvedSpanQuotes": resolved_quotes,
        },
    )


class SpanSupportSelector(SupportSelector):
    async def select(
        self,
        question: str,
        plan: RequirementPlan,
        evidence: tuple[Evidence, ...],
        documents: tuple[str, ...],
    ) -> SupportResult:
        payload: dict[str, Any] = {
            "question": question,
            "requirements": [r.model_dump() for r in plan.requirements],
            "requestedDocuments": list(documents),
            "evidence": [
                {
                    "evidenceId": f"E{i:03d}",
                    "documentId": e.document_id,
                    "path": e.hierarchy_path,
                    "spans": [s.payload() for s in source_spans(e.text, f"E{i:03d}")],
                }
                for i, e in enumerate(evidence, 1)
            ],
        }
        schema = SpanDecision.model_json_schema()
        schema["$defs"]["SpanProof"]["properties"]["spanIds"]["items"]["enum"] = [
            s["spanId"] for e in payload["evidence"] for s in e["spans"]
        ]
        messages = [
            ChatMessage(role="system", content=SPAN_SUPPORT_PROMPT),
            ChatMessage(role="user", content=json.dumps(payload, ensure_ascii=False)),
        ]
        try:
            with output_schema(schema), measure_stage("evidence_support"):
                content = await self.provider.complete_json(messages)
            decision = SpanDecision.model_validate_json(content)
        except (ProviderRequestError, ProviderResponseError):
            return SupportResult(evidence, "PROVIDER_ERROR", {})
        except ValueError:
            return SupportResult(evidence, "INVALID_SUPPORT", {})
        return select_span_support(evidence, plan, documents, decision.model_dump())

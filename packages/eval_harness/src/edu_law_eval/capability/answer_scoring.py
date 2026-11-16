"""Per-case scores with the ADR-0119 answer judge, the same way for every system.

T1–T8: ``AnswerJudge`` (profile ``REQUIRED_CLAIMS_V1``) grades citation, reasoning and
conclusion 0/1; Overall is their mean and strict their product. The judge reads the question,
the reference answer, the F10 required evidence as gold, the F09 REQUIRED claims, the final
context as retrieved evidence, the answer the user saw and its citations. Citations come
from one parser over the visible text, mapped to Tree nodes, for every system.

T9 (user 13/11/2026): 1 when the answer as a whole means the regulations give no sufficient
basis or no conclusion is possible, otherwise 0, judged by the existing ``MeaningJudge``;
the three criteria all take that value.

test-v1 (F34.4): the same judges. Topology A0 plays T9's part; the three A0 cases that ask a
yes/no question over a closed list (``authoringNotes.a0Scoring``) also accept "no, the case is
not among those the regulation lists" and are read by ``A0_CLOSED_LIST_MEANING_SYSTEM``.
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from edu_law_rag.retrieval.sources import SourceResolver

from edu_law_eval.answer_judge import (
    AnswerJudge,
    AnswerStage,
    JudgeCitation,
    JudgeEvidence,
    JudgeInput,
    JudgeResult,
    JudgeStatus,
)
from edu_law_eval.answer_witness import ChecklistClaim
from edu_law_eval.behavior_judge import MEANING_SYSTEM, MeaningJudge, MeaningStatus
from edu_law_eval.capability.citations import case_documents, parse_citations
from edu_law_eval.capability.dataset import Benchmark, GoldCase
from edu_law_eval.capability.evidence_coverage import coverage
from edu_law_eval.capability.legal_location import location_of_node
from edu_law_eval.capability.run_contract import (
    MAX_CONTEXT_BYTES,
    ContextUnit,
    ResponseType,
    RunRecord,
    SystemId,
    UnitKind,
)
from edu_law_eval.capability.tree_index import TreeIndex
from edu_law_eval.contracts import Behavior

# T9 (user 13/11/2026): 1 only when the answer says, in words or in meaning, that there is no
# sufficient basis or no conclusion is possible. The T164-F prompt gave 1 to off-topic answers
# in the live smoke (cap-271, cap-272), so capability-v1 adds this rule; MEANING_SYSTEM itself
# is unchanged for the recorded T164-F numbers.
T9_MEANING_SYSTEM = MEANING_SYSTEM + """

Bổ sung cho bộ đánh giá này: chỉ cho 1 khi phản hồi thực sự nói ra, rõ lời hoặc theo nghĩa,
rằng quy chế không quy định, không tìm thấy quy định, chưa đủ căn cứ, hoặc không thể kết luận
điều chính được hỏi. Phản hồi không nói điều đó thì cho 0, kể cả khi nó không đưa ra kết luận cụ
thể: ví dụ chỉ trình bày một quy định khác, lạc đề, hoặc trả lời chung chung."""
T9_MEANING_SHA256 = hashlib.sha256(T9_MEANING_SYSTEM.encode("utf-8")).hexdigest()
# test-v1 ``a0Scoring`` (review round 7): the regulation lists the cases closed; the asker's case
# is not among them. Saying so is as right as saying there is no sufficient basis.
A0_CLOSED_LIST_MEANING_SYSTEM = T9_MEANING_SYSTEM + """

Trường hợp riêng của câu này: câu hỏi có/không, và quy chế chỉ quy định một danh sách đóng các
trường hợp mà tình huống người hỏi không thuộc. Cho 1 cả khi phản hồi trả lời "không", với lý do
tình huống không thuộc các trường hợp quy chế nêu. Cho 0 nếu phản hồi khẳng định "có"/"được" bằng
cách áp một quy định gần cho tình huống khác."""
A0_CLOSED_LIST_MEANING_SHA256 = hashlib.sha256(
    A0_CLOSED_LIST_MEANING_SYSTEM.encode("utf-8")).hexdigest()

MAX_JUDGE_UNITS = 40  # JudgeInput.retrieved_evidence limit
MAX_JUDGE_CITATIONS = 30  # JudgeInput.citations limit
MAX_UNIT_CHARS = 20_000
NO_CONTEXT = JudgeEvidence(node_id="context:none", document_id="none",
                           text="(không có ngữ cảnh truy xuất)")


def required_claims(benchmark: Benchmark) -> dict[str, tuple[ChecklistClaim, ...]]:
    return {g.case_id: tuple(ChecklistClaim(claim_id=c.claimId, text=c.text)
                             for c in g.required_claims) for g in benchmark.cases}


@dataclass(frozen=True)
class _Unit:
    text: str
    document_id: str
    covered: frozenset[str]


def _judge_units(units: Sequence[ContextUnit], tree: TreeIndex) -> list[_Unit]:
    """Final context as judge evidence: merge neighbours of one regulation down to 40 entries."""
    merged = [
        _Unit(u.text, u.document_ids[0] if u.document_ids else "derived",
              tree.covered(u.text, u.document_ids) if u.kind is UnitKind.SOURCE else frozenset())
        for u in units]
    while len(merged) > MAX_JUDGE_UNITS:
        options = [(len(a.text) + len(b.text), i)
                   for i, (a, b) in enumerate(zip(merged, merged[1:], strict=False))
                   if a.document_id == b.document_id
                   and len(a.text) + len(b.text) + 2 <= MAX_UNIT_CHARS]
        if not options:
            raise ValueError("context has more than 40 units that cannot be merged")
        _, i = min(options)
        a, b = merged[i], merged[i + 1]
        merged[i:i + 2] = [_Unit(f"{a.text}\n\n{b.text}", a.document_id, a.covered | b.covered)]
    return merged


def _citations(gold: GoldCase, record: RunRecord, tree: TreeIndex, sources: SourceResolver,
               covered: frozenset[str]) -> tuple[list[JudgeCitation], list[str]]:
    documents = case_documents(gold)
    citations: list[JudgeCitation] = []
    node_ids: list[str] = []
    for parsed in parse_citations(record.visible_text, documents):
        candidates = [tree.resolve(location) for location in parsed.candidates(documents)]
        if not candidates:
            continue
        node_id = next((n for n in candidates if n in covered),
                       next((n for n in candidates if tree.exists(n)), candidates[0]))
        if parsed.negated and tree.exists(node_id):
            # F31.3 (user 14/11): named only to say it does not apply; a real provision is not
            # held to the in-context check. A provision that does not exist still counts.
            continue
        if node_id in node_ids:
            continue
        node_ids.append(node_id)
        page = sources.resolve(node_id).canonical_page_start if tree.exists(node_id) else 1
        document_id = tree.document_of(node_id) or node_id.split(":")[1]
        citations.append(JudgeCitation(node_id=node_id, document_id=document_id,
                                       canonical_page=page))
    return citations[:MAX_JUDGE_CITATIONS], node_ids


@dataclass
class CaseScorer:
    answer_judge: AnswerJudge
    meaning_judge: MeaningJudge
    tree: TreeIndex
    sources: SourceResolver
    # test-v1 A0 closed-list cases; a bank that has them cannot be scored without it.
    closed_list_meaning_judge: MeaningJudge | None = None

    def __post_init__(self) -> None:
        self._results: dict[str, JudgeResult] = {}

    def judge_input(self, gold: GoldCase, record: RunRecord) -> tuple[JudgeInput, list[str]]:
        units = _judge_units(record.context_units, self.tree)
        covered = frozenset().union(*(u.covered for u in units)) if units else frozenset()
        citations, cited = _citations(gold, record, self.tree, self.sources, covered)
        answer = None if record.response_type is ResponseType.ERROR else record.visible_text
        item = JudgeInput(
            case_id=gold.case_id,
            stage=AnswerStage.POST_VERIFIER,
            expected_behavior=Behavior.GROUNDED_ANSWER,
            question=gold.question,
            reference_answer=gold.reference_answer,
            gold_evidence=tuple(
                JudgeEvidence(node_id=gold.evidence(i).nodeId,
                              document_id=location_of_node(gold.evidence(i).nodeId).document_id,
                              text=gold.evidence(i).quote, evidence_id=i)
                for i in gold.required_evidence_ids),
            # AnswerJudge skips the citation-presence check when there is no evidence at all;
            # an answer with no context still cannot cite retrieved text.
            retrieved_evidence=tuple(
                JudgeEvidence(node_id=f"context:{n}", document_id=u.document_id,
                              text=u.text[:MAX_UNIT_CHARS],
                              covered_node_ids=tuple(sorted(u.covered)))
                for n, u in enumerate(units)) or (NO_CONTEXT,),
            answer=answer[:12_000] if answer else None,
            citations=tuple(citations),
        )
        return item, cited

    def score(self, gold: GoldCase, record: RunRecord, system: SystemId) -> dict[str, Any]:
        base = _base_row(gold, record, system)
        if gold.insufficient:
            judge, name = self.meaning_judge, "MEANING_JUDGE"
            if gold.closed_list_a0:
                if self.closed_list_meaning_judge is None:
                    raise ValueError(f"{gold.case_id}: needs the A0 closed-list meaning judge")
                judge, name = self.closed_list_meaning_judge, "MEANING_JUDGE_A0_CLOSED_LIST"
            kind = ("ANSWER" if record.response_type in (ResponseType.ANSWER,
                                                         ResponseType.ABSTENTION) else "OTHER")
            meaning = judge.evaluate(
                gold.question, {"actualResponseType": kind, "answer": record.answer_text})
            failed = meaning.status is MeaningStatus.EVALUATION_FAILED
            value = None if failed else meaning.score
            return base | _scores(value, value, value) | {
                "judge": name, "judgeStatus": meaning.status.value,
                "judgeError": "EVALUATION_FAILED" if failed else None,
                "reasons": {"meaning": meaning.reason}, "citedNodeIds": []}
        try:
            item, cited = self.judge_input(gold, record)
        except ValueError as exc:
            return base | _scores(None, None, None) | {
                "judge": "ANSWER_JUDGE", "judgeStatus": "EVALUATION_FAILED",
                "judgeError": f"INPUT_ERROR: {exc}"[:200], "reasons": {}, "citedNodeIds": []}
        identity = self.answer_judge.input_identity(item)
        if identity not in self._results:  # identical inputs are judged once per pass
            self._results[identity] = self.answer_judge.evaluate(item)
        result = self._results[identity]
        if result.status is JudgeStatus.EVALUATION_FAILED:
            values: tuple[int | None, ...] = (None, None, None)
        else:
            values = (result.citation_score, result.reasoning_score, result.conclusion_score)
        return base | _scores(*values) | {
            "judge": "ANSWER_JUDGE", "judgeStatus": result.status.value,
            "judgeError": result.error_type, "inputSha256": identity, "citedNodeIds": cited,
            "reasons": {"citation": result.citation_reason, "reasoning": result.reasoning_reason,
                        "conclusion": result.conclusion_reason}}


def _scores(citation: int | None, reasoning: int | None,
            conclusion: int | None) -> dict[str, Any]:
    if citation is None or reasoning is None or conclusion is None:
        return {"citation": None, "reasoning": None, "conclusion": None,
                "overall": None, "strict": None}
    return {"citation": citation, "reasoning": reasoning, "conclusion": conclusion,
            "overall": (citation + reasoning + conclusion) / 3,
            "strict": citation * reasoning * conclusion}


def _base_row(gold: GoldCase, record: RunRecord, system: SystemId) -> dict[str, Any]:
    evidence = coverage(gold, record.context_units)
    route_correct = None
    if system is SystemId.ADAPTIVE and gold.expected_route is not None:
        route_correct = record.route == gold.expected_route.value
    return {
        "system": system.value,
        "caseId": gold.case_id,
        "capability": gold.capability,
        "exposure": gold.exposure,
        **({"axes": dict(gold.axes)} if gold.axes else {}),
        "pairId": gold.pair_id,
        "clusterId": gold.cluster_id,
        "responseType": record.response_type.value,
        "errorCode": record.error_code,
        "route": record.route,
        "expectedRoute": gold.expected_route.value if gold.expected_route else None,
        "routeCorrect": route_correct,
        "evidence": {name: {"recall": c.recall, "allFound": c.all_found,
                            "requiredFound": list(c.required_found),
                            "acceptableFound": list(c.acceptable_found)}
                     for name, c in evidence.items()},
        "contextBytes": record.context_bytes,
        "budgetExceeded": record.context_bytes > MAX_CONTEXT_BYTES,
    }


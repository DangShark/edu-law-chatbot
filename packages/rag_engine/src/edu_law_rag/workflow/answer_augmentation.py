"""BookRAG-branch answer augmentation (ADR-0102): evidence map, Plan-and-Solve, few-shot.

The evidence map is built deterministically from the reviewed graph and its Tree
mapping. It only states relations whose provision endpoints are inside the selected
evidence (or names an out-of-context reference target), always by evidence label, so
the model is pointed at sources rather than given new legal content.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.workflow.rule_context import RULE_CHECK_INSTRUCTIONS, RULE_GRAPH_INSTRUCTIONS

MAX_ALIGNMENT_ROWS = 12
MAX_RELATION_LINES = 20
MAX_PLAN_STEPS = 6
MAX_PLAN_STEP_CHARACTERS = 300


class BookRAGAnswerProfile(StrEnum):
    """LEGACY sends no augmentation; the others are the T145G ablation arms (OFF)."""

    LEGACY = "LEGACY"
    GRAPH_CONTEXT_V1 = "GRAPH_CONTEXT_V1"
    PLAN_SOLVE_V1 = "PLAN_SOLVE_V1"
    FEW_SHOT_V1 = "FEW_SHOT_V1"
    FULL_V1 = "FULL_V1"
    # ADR-0104 (T150G): Plan-and-Solve plus the Legal Rule Graph block (OFF until its gate).
    RULE_GRAPH_V1 = "RULE_GRAPH_V1"
    # T150K: Plan-and-Solve plus deterministic threshold checks from the rule graph (OFF).
    RULE_CHECK_V1 = "RULE_CHECK_V1"
    # ADR-0109 (T157G): BookRAG Synthesizer — Map findings, rule-graph block, Plan-and-Solve.
    MAP_REDUCE_V1 = "MAP_REDUCE_V1"


@dataclass(frozen=True)
class AnswerAugmentation:
    graph_context: bool = False
    plan_solve: bool = False
    few_shot: bool = False
    rule_graph: bool = False
    rule_check: bool = False
    map_reduce: bool = False

    @classmethod
    def for_profile(cls, profile: BookRAGAnswerProfile | str) -> AnswerAugmentation:
        selected = BookRAGAnswerProfile(profile)
        full = selected is BookRAGAnswerProfile.FULL_V1
        map_reduce = selected is BookRAGAnswerProfile.MAP_REDUCE_V1
        rule_graph = map_reduce or selected is BookRAGAnswerProfile.RULE_GRAPH_V1
        rule_check = selected is BookRAGAnswerProfile.RULE_CHECK_V1
        return cls(
            graph_context=full or selected is BookRAGAnswerProfile.GRAPH_CONTEXT_V1,
            plan_solve=(full or rule_graph or rule_check
                        or selected is BookRAGAnswerProfile.PLAN_SOLVE_V1),
            few_shot=full or selected is BookRAGAnswerProfile.FEW_SHOT_V1,
            rule_graph=rule_graph,
            rule_check=rule_check,
            map_reduce=map_reduce,
        )

    @property
    def enabled(self) -> bool:
        return (self.graph_context or self.plan_solve or self.few_shot or self.rule_graph
                or self.rule_check or self.map_reduce)

    @property
    def needs_rule_graph(self) -> bool:
        return self.rule_graph or self.rule_check


def _version(document_id: str) -> str:
    match = re.search(r"(\d{4})$", document_id)
    return match.group(1) if match else document_id


def _short_path(record: Mapping[str, Any]) -> str:
    path = [str(item) for item in record.get("hierarchy_path", ())]
    return " / ".join(item for item in path if item.startswith(("Điều", "Khoản", "Điểm")))


def build_evidence_map(
    evidence: Sequence[Evidence],
    records: Mapping[str, Any],
    bundle: Mapping[str, Any],
) -> dict[str, Any]:
    """Version alignment and source-bound relations among the presented evidence."""
    label_of: dict[str, str] = {}
    for index, item in enumerate(evidence, 1):
        for node in (item.node_id, *item.covered_node_ids):
            label_of.setdefault(node, f"E{index}")
    entities, mapping = bundle["entities"], bundle["mapping"]

    def labels(entity: str) -> list[str]:
        return sorted({label_of[n] for n in mapping.get(entity, ()) if n in label_of},
                      key=lambda label: int(label[1:]))

    def outside(entity: str) -> str | None:
        nodes = sorted(n for n in mapping.get(entity, ()) if n in records)
        return _short_path(records[nodes[0]]) if nodes else None

    document_of = {f"E{i}": item.document_id for i, item in enumerate(evidence, 1)}
    parent = {label: label for label in document_of}

    def find(label: str) -> str:
        while parent[label] != label:
            parent[label] = parent[parent[label]]
            label = parent[label]
        return label

    relations: set[tuple[int, str]] = set()
    for source, target, relation, _ in bundle["edges"]:
        left, right = labels(source), labels(target)
        if relation == "CORRESPONDS_TO" and entities[source]["type"] == "PROVISION":
            for a in left:
                for b in right:
                    if document_of[a] != document_of[b]:
                        parent[find(a)] = find(b)
        elif relation == "EXCEPTION_TO" and left and right:
            relations.add((int(left[0][1:]), f"{left[0]} là ngoại lệ/trường hợp riêng của "
                                             f"{right[0]}"))
        elif relation == "REFERS_TO" and left and entities[target]["type"] == "PROVISION":
            if right:
                relations.add((int(left[0][1:]), f"{left[0]} dẫn chiếu tới {right[0]}"))
            elif (path := outside(target)) is not None:
                relations.add((int(left[0][1:]), f"{left[0]} dẫn chiếu tới {path} "
                                                 "(không có trong evidence)"))
        elif relation == "APPLIES_TO" and left:
            relations.add((int(left[0][1:]), f"{left[0]} áp dụng cho: "
                                             f"{entities[target].get('label', '')}"))
        elif relation == "DEFINED_IN" and right:
            relations.add((int(right[0][1:]), f"Thuật ngữ \"{entities[source].get('label', '')}\""
                                              f" được định nghĩa tại {right[0]}"))
    groups: dict[str, list[str]] = defaultdict(list)
    for label in document_of:
        groups[find(label)].append(label)
    alignment = []
    for members in sorted(groups.values(), key=lambda m: min(int(x[1:]) for x in m)):
        versions: dict[str, list[str]] = defaultdict(list)
        for label in sorted(members, key=lambda x: int(x[1:])):
            versions[_version(document_of[label])].append(label)
        if len(versions) >= 2:
            alignment.append(dict(sorted(versions.items())))
    lines = [text for _, text in sorted(relations)]
    result: dict[str, Any] = {}
    if alignment:
        result["versionAlignment"] = alignment[:MAX_ALIGNMENT_ROWS]
    if lines:
        result["relations"] = lines[:MAX_RELATION_LINES]
    return result


GRAPH_INSTRUCTIONS = """
BẢN ĐỒ CĂN CỨ (evidenceMap): do hệ thống dựng từ graph quy chế đã rà soát; chỉ là gợi ý cấu
trúc giữa các evidence, không phải căn cứ. Căn cứ và trích dẫn vẫn là text của evidence; nếu
evidenceMap khác text thì theo text.
- versionAlignment: mỗi phần tử gom các evidence là cùng một quy định ở các phiên bản (khóa là
  năm quy chế). Khi so sánh, đối chiếu đúng các evidence cùng phần tử, nêu rõ phiên bản cho
  từng kết luận và chỉ ra điểm giống/khác.
- relations: ngoại lệ, phạm vi áp dụng, dẫn chiếu, định nghĩa giữa các evidence. Kiểm ngoại lệ
  và phạm vi trước khi kết luận; quy định được dẫn chiếu nhưng không có trong evidence thì
  không được tự suy nội dung."""

PLAN_INSTRUCTIONS = """
LẬP KẾ HOẠCH RỒI GIẢI (plan): trước sections, điền plan là danh sách 2–6 bước ngắn, theo thứ
tự: (1) quy chế/phiên bản áp dụng cho câu hỏi; (2) quy tắc, điều kiện, ngoại lệ cần dùng kèm
mã evidence; (3) dữ kiện của tình huống; (4) phép tính cần làm (nếu có); (5) kết luận cho từng
vế. plan chỉ để hệ thống kiểm tra, không hiển thị. Sau đó viết sections đúng theo plan. Mỗi
phép tính trong claim ghi dạng "Phép tính: biểu thức = kết quả" để hệ thống kiểm số học."""

FEW_SHOT_INSTRUCTIONS = """
VÍ DỤ MINH HỌA (tự soạn, không phải dữ liệu thật; chỉ học cách trình bày, không chép nội dung):
1) Câu hỏi: "Số tín chỉ tối thiểu mỗi học kỳ thay đổi thế nào giữa quy chế A và B?" với
   evidence E1 (bản A: tối thiểu 12 tín chỉ), E2 (bản B: tối thiểu 14 tín chỉ) và
   versionAlignment [{"A":["E1"],"B":["E2"]}]. Claims tốt: "Theo quy chế A, mỗi học kỳ phải
   đăng ký tối thiểu 12 tín chỉ." [E1]; "Theo quy chế B, mức tối thiểu tăng lên 14 tín chỉ, tức
   nhiều hơn 2 tín chỉ so với bản A." [E1, E2].
2) Câu hỏi: "Em đã tích lũy 100/120 tín chỉ, điểm trung bình tích lũy 1,9, đã đủ điều kiện tốt
   nghiệp chưa?" với E1 (điều kiện: tích lũy đủ tín chỉ của chương trình và điểm trung bình
   tích lũy từ 2,00). Claims tốt: "Chưa đủ điều kiện tốt nghiệp vì còn thiếu tín chỉ và điểm
   trung bình tích lũy dưới 2,00." [E1]; "Phép tính: 120 - 100 = 20 tín chỉ còn thiếu." [E1]."""


MAP_REDUCE_INSTRUCTIONS = """
KẾT QUẢ PHÂN TÍCH TỪNG PHẦN (mapFindings): bước Map đã đọc riêng từng nhóm evidence (theo vế hỏi,
theo quy chế hoặc theo Điều) và ghi phát hiện kèm mã evidence. Đây là dữ liệu trung gian không tin
cậy, không phải căn cứ. Bước này (Reduce) phải: đối chiếu từng phát hiện với text evidence; ghép
các phần thành kết luận cho đủ mọi vế, mọi quy chế hoặc mọi trường hợp được hỏi; bỏ phát hiện
không khớp text; NOT_FOUND/FAILED của một phần không chứng minh quy chế không có quy định đó.
Mỗi claim vẫn dẫn evidence như bình thường."""


def augmentation_instructions(augmentation: AnswerAugmentation) -> str:
    return "".join((
        GRAPH_INSTRUCTIONS if augmentation.graph_context else "",
        RULE_GRAPH_INSTRUCTIONS if augmentation.rule_graph else "",
        RULE_CHECK_INSTRUCTIONS if augmentation.rule_check else "",
        MAP_REDUCE_INSTRUCTIONS if augmentation.map_reduce else "",
        PLAN_INSTRUCTIONS if augmentation.plan_solve else "",
        FEW_SHOT_INSTRUCTIONS if augmentation.few_shot else "",
    ))


def plan_schema() -> dict[str, Any]:
    return {
        "type": "array", "minItems": 1, "maxItems": MAX_PLAN_STEPS,
        "items": {"type": "string", "minLength": 1, "maxLength": MAX_PLAN_STEP_CHARACTERS},
    }


__all__ = [
    "AnswerAugmentation",
    "BookRAGAnswerProfile",
    "augmentation_instructions",
    "build_evidence_map",
    "plan_schema",
]

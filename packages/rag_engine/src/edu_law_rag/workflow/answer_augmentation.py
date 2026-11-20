"""HierarchicalRAG-branch answer augmentation (ADR-0102): evidence map, Plan-and-Solve, few-shot.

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
from edu_law_rag.retrieval.rule_graph.graph_v3 import EdgeRelation, GraphIndex
from edu_law_rag.retrieval.rule_graph.release import RuleGraph
from edu_law_rag.workflow.rule_context import RULE_CHECK_INSTRUCTIONS, RULE_GRAPH_INSTRUCTIONS

MAX_ALIGNMENT_ROWS = 12
MAX_RELATION_LINES = 20
MAX_CONCEPT_ROWS = 12
MAX_CONCEPT_SPREAD = 6
MAX_PLAN_STEPS = 6
MAX_PLAN_STEP_CHARACTERS = 300


class HierarchicalRAGAnswerProfile(StrEnum):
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
    # ADR-0109 (T157G): HierarchicalRAG Synthesizer — Map findings, rule-graph block,
    # Plan-and-Solve.
    MAP_REDUCE_V1 = "MAP_REDUCE_V1"
    # ADR-0114 (T163C): the Graph v3 relation block of the Hierarchical branch, without and
    # with Plan-and-Solve (OFF; the Plan-and-Solve choice is the user's, with measurements).
    GRAPH_V3_MAP_V1 = "GRAPH_V3_MAP_V1"
    GRAPH_V3_MAP_PLAN_V1 = "GRAPH_V3_MAP_PLAN_V1"


class PlanSolveGate(StrEnum):
    """ADR-0114 D: OFF leaves Plan-and-Solve to the branch profile; REASONING_R_V1 turns it on
    for router V7 reasoning types R1–R5 on both branches alike (T163D arm b, OFF)."""

    OFF = "OFF"
    REASONING_R_V1 = "REASONING_R_V1"


class IclGate(StrEnum):
    """T164 Q4: ALL_V1 adds the worked examples to every grounded answer on both branches
    (OFF; the measured choice is the user's)."""

    OFF = "OFF"
    ALL_V1 = "ALL_V1"


class RelationMapGate(StrEnum):
    """T164 Q5 (mentor's suggestion): ALL_V1 sends the Graph/Tree/Link relation block with every
    grounded answer on both branches (OFF; the measured choice is the user's)."""

    OFF = "OFF"
    ALL_V1 = "ALL_V1"


PLAN_SOLVE_TYPES = frozenset({
    "R1_CROSS_DOCUMENT", "R2_REFERENCE_EXCEPTION", "R3_MULTI_HOP_CHAIN", "R4_CALCULATION",
    "R5_STRUCTURE_AGGREGATE",
})


@dataclass(frozen=True)
class AnswerAugmentation:
    graph_context: bool = False
    plan_solve: bool = False
    few_shot: bool = False
    rule_graph: bool = False
    rule_check: bool = False
    map_reduce: bool = False
    graph_v3: bool = False
    icl: bool = False  # T164 Q4 gate, both branches
    relation_map: bool = False  # T164 Q5 gate, both branches

    @classmethod
    def for_profile(cls, profile: HierarchicalRAGAnswerProfile | str) -> AnswerAugmentation:
        selected = HierarchicalRAGAnswerProfile(profile)
        full = selected is HierarchicalRAGAnswerProfile.FULL_V1
        map_reduce = selected is HierarchicalRAGAnswerProfile.MAP_REDUCE_V1
        rule_graph = map_reduce or selected is HierarchicalRAGAnswerProfile.RULE_GRAPH_V1
        rule_check = selected is HierarchicalRAGAnswerProfile.RULE_CHECK_V1
        graph_v3 = selected in (HierarchicalRAGAnswerProfile.GRAPH_V3_MAP_V1,
                                HierarchicalRAGAnswerProfile.GRAPH_V3_MAP_PLAN_V1)
        return cls(
            graph_context=(full or graph_v3
                           or selected is HierarchicalRAGAnswerProfile.GRAPH_CONTEXT_V1),
            plan_solve=(full or rule_graph or rule_check
                        or selected in (HierarchicalRAGAnswerProfile.PLAN_SOLVE_V1,
                                        HierarchicalRAGAnswerProfile.GRAPH_V3_MAP_PLAN_V1)),
            few_shot=full or selected is HierarchicalRAGAnswerProfile.FEW_SHOT_V1,
            rule_graph=rule_graph,
            rule_check=rule_check,
            map_reduce=map_reduce,
            graph_v3=graph_v3,
        )

    @property
    def enabled(self) -> bool:
        return (self.graph_context or self.plan_solve or self.few_shot or self.rule_graph
                or self.rule_check or self.map_reduce or self.icl or self.relation_map)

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
    same: list[tuple[str, str]] = []
    relations: set[tuple[int, str]] = set()
    for source, target, relation, _ in bundle["edges"]:
        left, right = labels(source), labels(target)
        if relation == "CORRESPONDS_TO" and entities[source]["type"] == "PROVISION":
            same.extend((a, b) for a in left for b in right)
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
    return _map(document_of, same, relations)


def _map(document_of: Mapping[str, str], same: Sequence[tuple[str, str]],
         relations: set[tuple[int, str]]) -> dict[str, Any]:
    """``versionAlignment`` groups labels joined across regulations; ``relations`` lines."""
    parent = {label: label for label in document_of}

    def find(label: str) -> str:
        while parent[label] != label:
            parent[label] = parent[parent[label]]
            label = parent[label]
        return label

    for a, b in same:
        if document_of[a] != document_of[b]:
            parent[find(a)] = find(b)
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


GRAPH_V3_RELATION_TEXT = {
    EdgeRelation.REFERS_TO: "{a} dẫn chiếu tới {b}",
    EdgeRelation.EXCEPTION_TO: "{a} là ngoại lệ/giới hạn của quy định ở {b}",
    EdgeRelation.LEADS_TO: "hệ quả/trạng thái ở {a} là điều kiện áp dụng quy định ở {b}",
    EdgeRelation.REQUIRES: "{a} đòi điều kiện tiên quyết được quy định ở {b}",
    EdgeRelation.PARAMETER_OF: "{a} cung cấp ngưỡng/hệ số/công thức dùng ở {b}",
}


def build_graph_v3_map(evidence: Sequence[Evidence], graph: GraphIndex) -> dict[str, Any]:
    """ADR-0114 D: Graph v3 edges between the presented evidence, by evidence label.

    An edge end matches the first evidence that holds it, a node of its subtree or an
    ancestor (the Link). A reference to a provision outside the evidence is named by its
    Tree path, never by its content.
    """
    label_of: dict[str, str] = {}
    for index, item in enumerate(evidence, 1):
        for node in (item.node_id, *item.covered_node_ids):
            label_of.setdefault(node, f"E{index}")

    def label(node: str) -> str | None:
        if node not in graph.tree.nodes:
            return None
        return next((label_of[a] for a in graph.ordered_anchors(node) if a in label_of), None)

    document_of = {f"E{i}": item.document_id for i, item in enumerate(evidence, 1)}
    same: list[tuple[str, str]] = []
    relations: set[tuple[int, str]] = set()
    for edge in sorted(graph.edges, key=lambda e: e.edge_id):
        a, b = label(edge.source), label(edge.target)
        if a is None or a == b:
            continue
        if edge.relation is EdgeRelation.CORRESPONDS_TO:
            if b is not None:
                same.append((a, b))
        elif b is not None:
            relations.add((int(a[1:]), GRAPH_V3_RELATION_TEXT[edge.relation].format(a=a, b=b)))
        elif edge.relation is EdgeRelation.REFERS_TO:
            path = " / ".join(item for item in graph.tree.nodes[edge.target].path
                              if item.startswith(("Điều", "Khoản", "Điểm")))
            relations.add((int(a[1:]), f"{a} dẫn chiếu tới {path} (không có trong evidence)"))
    return _map(document_of, same, relations)


def build_relation_map(evidence: Sequence[Evidence], graph: GraphIndex,
                       rule_graph: RuleGraph) -> dict[str, Any]:
    """T164 Q5: the Graph v3 block plus the Tree and Link relations among the evidence.

    ``sameArticle`` (Tree) groups evidence units under one Article; ``sharedConcepts`` (Link)
    names a concept the rules of two to ``MAX_CONCEPT_SPREAD`` units are about. Both are by
    evidence label and Tree heading or concept label only, never new legal content."""
    result = build_graph_v3_map(evidence, graph)
    labels = [f"E{i}" for i in range(1, len(evidence) + 1)]
    articles: dict[str, list[str]] = defaultdict(list)
    about: dict[str, list[str]] = defaultdict(list)
    for label, item in zip(labels, evidence, strict=True):
        nodes = tuple(dict.fromkeys((item.node_id, *item.covered_node_ids)))
        anchors = (graph.ordered_anchors(item.node_id) if item.node_id in graph.tree.nodes
                   else [])
        article = next((a for a in anchors if graph.tree.nodes[a].node_type == "ARTICLE"),
                       None)
        if article is not None and label not in articles[article]:
            articles[article].append(label)
        for concept in dict.fromkeys(c for node in nodes
                                     for card in rule_graph.rules_by_node.get(node, ())
                                     for c in card.about):
            about[concept].append(label)
    same = [{"article": (f"{graph.tree.nodes[a].path[-1]} "
                         f"({_version(graph.tree.nodes[a].document_id)})"),
             "evidence": members} for a, members in articles.items() if len(members) >= 2]
    concepts = {c.concept_id: c for c in rule_graph.vocabulary.concepts}
    shared = sorted(((concepts[c].label, members) for c, members in about.items()
                     if c in concepts and not concepts[c].stop
                     and 2 <= len(members) <= MAX_CONCEPT_SPREAD),
                    key=lambda row: (-len(row[1]), int(row[1][0][1:]), row[0]))
    if same:
        result["sameArticle"] = same[:MAX_ALIGNMENT_ROWS]
    if shared:
        result["sharedConcepts"] = [{"concept": label, "evidence": members}
                                    for label, members in shared[:MAX_CONCEPT_ROWS]]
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


# T164 Q4 (ADR-0116 §5): worked examples for both branches, one per reasoning type. Regulations
# "A/B", cases and numbers are invented: the model learns how to reason and cite, never legal
# content. User-approved text (26/10), byte for byte without its final newline:
# ICL_V1_SOURCE, hash ICL_V1_SHA256 (checked by the tests and by the Q4 harness on resume).
ICL_V1_SOURCE = "docs/operations/t164-icl-examples-approved-20261026.txt"
ICL_V1_SHA256 = "c4fd4a7492d30c9cc0da2d2f907b9150bd1cbb8ed55dfb06b33bb4d22ded3f4f"
ICL_V1_INSTRUCTIONS = (
    "\nVÍ DỤ MINH HỌA: toàn bộ quy chế A/B, tình huống và số liệu dưới đây là giả định,"
    " không phải nội dung pháp luật thật. Chỉ học cách lập luận và gắn căn cứ. Nhãn E"
    " chỉ có nghĩa trong từng ví dụ. Khi trả lời câu hỏi thật, chỉ dùng text evidence"
    " đang được cung cấp; không lấy quy tắc, con số hoặc nhãn từ các ví dụ làm căn cứ."
    "\n"
    '\n1) Tra một quy định. Câu hỏi: "Theo quy chế A, đơn xin nghỉ học tạm thời nộp cho'
    ' ai?"'
    '\n   E1 (quy chế A): "Sinh viên nộp đơn xin nghỉ học tạm thời cho đơn vị đào tạo."'
    '\n   Claim: "Theo quy chế A, đơn xin nghỉ học tạm thời nộp cho đơn vị đào tạo."'
    " [E1]."
    "\n   Không thêm thời hạn hoặc giấy tờ mà evidence không nêu."
    "\n"
    '\n2) Đối chiếu với ngưỡng. Câu hỏi: "Theo quy chế A, em có điểm trung bình tích'
    ' lũy 2,3; riêng điều kiện điểm để đăng ký học vượt đã đạt chưa?"'
    '\n   E1 (quy chế A): "Để đăng ký học vượt, sinh viên phải có điểm trung bình tích'
    ' lũy từ 2,50 trở lên."'
    '\n   Claims: "Ngưỡng điểm trung bình tích lũy là từ 2,50 trở lên." [E1]; "2,3 <'
    ' 2,50, nên chưa đạt riêng điều kiện điểm này." [E1].'
    "\n   Dữ kiện 2,3 do câu hỏi cung cấp; không suy ra đã xét đủ mọi điều kiện khác."
    "\n"
    '\n3) So sánh phiên bản. Câu hỏi: "Thời gian tối đa để hoàn thành chương trình X'
    ' khác nhau thế nào giữa A và B?"'
    '\n   E1 (quy chế A): "Thời gian tối đa hoàn thành chương trình X là 6 học kỳ."'
    '\n   E2 (quy chế B): "Thời gian tối đa hoàn thành chương trình X là 8 học kỳ."'
    "\n   Hai evidence cùng một phần tử versionAlignment; vẫn kiểm nội dung và phạm vi"
    " trong text."
    '\n   Claims: "A quy định tối đa 6 học kỳ để hoàn thành chương trình X." [E1]; "B'
    ' quy định tối đa 8 học kỳ, nhiều hơn A 2 học kỳ (8 - 6 = 2)." [E1, E2].'
    "\n   Không suy thứ tự ban hành chỉ từ tên A/B hoặc bản đồ căn cứ."
    "\n"
    '\n4) Dẫn chiếu và ngoại lệ. Theo quy chế A giả định, E1: "Sinh viên được rút học'
    ' phần, trừ trường hợp tại E2"; E2: "Không được rút học phần sau tuần thứ năm kể'
    ' từ đầu học kỳ."'
    '\n   Câu hỏi: "Theo A, ở tuần thứ sáu kể từ đầu học kỳ có được rút học phần không?"'
    '\n   Claim: "Không được rút theo các quy định này, vì tuần thứ sáu đã sau tuần thứ'
    ' năm." [E1, E2].'
    "\n   Đọc quy định được dẫn chiếu rồi áp ngoại lệ. Nếu không có text E2 thì nêu"
    " thiếu căn cứ, không tự đoán."
    "\n"
    '\n5) Chuỗi hai quy tắc. Theo quy chế A giả định, E1: "Hồ sơ nộp sau hạn được xếp'
    ' loại không hợp lệ"; E2: "Chỉ hồ sơ hợp lệ được đưa vào danh sách sắp lịch."'
    '\n   Câu hỏi: "Hồ sơ của em được xác nhận nộp sau hạn. Theo A, hồ sơ đó có được'
    ' đưa vào danh sách sắp lịch không?"'
    '\n   Claims: "Hồ sơ nộp sau hạn nên không hợp lệ." [E1]; "Hồ sơ này chưa được đưa'
    ' vào danh sách sắp lịch vì không đáp ứng yêu cầu hồ sơ hợp lệ." [E1, E2].'
    "\n   Kết luận chỉ về danh sách này; không tự thêm hình thức xử lý hoặc quyền khiếu"
    " nại."
    "\n"
    '\n6) Tính toán. E1 (quy chế A giả định): "Điểm trung bình của các học phần được'
    " tính bằng tổng điểm quy đổi nhân tín chỉ chia tổng tín chỉ của các học phần được"
    ' tính"; E2: "Quy đổi giả định A = 4,0; B = 3,0"; E3: "Học phần điều kiện không'
    ' tính vào điểm trung bình này."'
    '\n   Câu hỏi: "Chỉ với ba học phần sau, điểm trung bình theo A là bao nhiêu: học'
    " phần thường 3 tín chỉ A, học phần thường 2 tín chỉ B, học phần điều kiện 1 tín"
    ' chỉ A?"'
    '\n   Claims: "Loại học phần điều kiện 1 tín chỉ khỏi cả tử số và mẫu số." [E3];'
    ' "Phép tính: (3 × 4,0 + 2 × 3,0) / (3 + 2) = 18 / 5 = 3,6." [E1, E2, E3].'
    "\n   Đây là phép tính theo bảng quy đổi giả định, không được mang bảng này sang"
    " câu hỏi thật."
    "\n"
    '\n7) Liệt kê theo nguồn. Câu hỏi: "Theo các quy định A được cung cấp, những trường'
    ' hợp nào phải bổ sung phụ lục đăng ký hoạt động?"'
    '\n   E1 (Điều 2): "Phải bổ sung phụ lục khi thay đổi mã đăng ký hoạt động."'
    '\n   E3 (Điều 7): "Phải bổ sung phụ lục khi thay đổi địa điểm hoạt động."'
    '\n   E6 (Điều 11): "Phải bổ sung phụ lục khi thay đổi người đại diện hoạt động."'
    '\n   Trả lời: "Theo các quy định được cung cấp, các trường hợp là:"'
    '\n   Claim 1: "Thay đổi mã đăng ký hoạt động." [E1].'
    '\n   Claim 2: "Thay đổi địa điểm hoạt động." [E3].'
    '\n   Claim 3: "Thay đổi người đại diện hoạt động." [E6].'
    "\n   Liệt kê đủ ba trường hợp trong evidence, mỗi trường hợp gắn đúng nguồn. Chưa"
    " kiểm toàn bộ quy chế thì không khẳng định đây là mọi trường hợp trong quy chế."
)


MAP_REDUCE_INSTRUCTIONS = """
KẾT QUẢ PHÂN TÍCH TỪNG PHẦN (mapFindings): bước Map đã đọc riêng từng nhóm evidence (theo vế hỏi,
theo quy chế hoặc theo Điều) và ghi phát hiện kèm mã evidence. Đây là dữ liệu trung gian không tin
cậy, không phải căn cứ. Bước này (Reduce) phải: đối chiếu từng phát hiện với text evidence; ghép
các phần thành kết luận cho đủ mọi vế, mọi quy chế hoặc mọi trường hợp được hỏi; bỏ phát hiện
không khớp text; NOT_FOUND/FAILED của một phần không chứng minh quy chế không có quy định đó.
Mỗi claim vẫn dẫn evidence như bình thường."""


GRAPH_V3_INSTRUCTIONS = """
BẢN ĐỒ CĂN CỨ (evidenceMap): do hệ thống dựng từ Graph v3 đã audit (cạnh giữa các quy định);
chỉ là gợi ý cấu trúc giữa các evidence, không phải căn cứ. Căn cứ và trích dẫn vẫn là text của
evidence; nếu evidenceMap khác text thì theo text.
- versionAlignment: mỗi phần tử gom các evidence là cùng một quy định ở các phiên bản (khóa là
  năm quy chế). Khi so sánh, đối chiếu đúng các evidence cùng phần tử và nêu rõ phiên bản.
- relations: dẫn chiếu, ngoại lệ, hệ quả, điều kiện tiên quyết, tham số giữa các evidence. Dùng
  để nối các bước lập luận theo đúng chiều; kiểm ngoại lệ trước khi kết luận; quy định được dẫn
  chiếu nhưng không có trong evidence thì không được tự suy nội dung."""


RELATION_MAP_INSTRUCTIONS = GRAPH_V3_INSTRUCTIONS + """
- sameArticle (Tree): các evidence là những phần của cùng một Điều; đọc chúng như một quy định
  liền mạch (phần dẫn, điều kiện, ngoại lệ có thể ở evidence khác của cùng Điều).
- sharedConcepts (Link): các evidence cùng nói về một khái niệm; khi lập luận về khái niệm đó,
  xét đủ các evidence được liệt kê trước khi kết luận."""


def augmentation_instructions(augmentation: AnswerAugmentation) -> str:
    graph = (RELATION_MAP_INSTRUCTIONS if augmentation.relation_map
             else GRAPH_V3_INSTRUCTIONS if augmentation.graph_v3 else GRAPH_INSTRUCTIONS)
    return "".join((
        graph if augmentation.graph_context else "",
        RULE_GRAPH_INSTRUCTIONS if augmentation.rule_graph else "",
        RULE_CHECK_INSTRUCTIONS if augmentation.rule_check else "",
        MAP_REDUCE_INSTRUCTIONS if augmentation.map_reduce else "",
        PLAN_INSTRUCTIONS if augmentation.plan_solve else "",
        FEW_SHOT_INSTRUCTIONS if augmentation.few_shot else "",
        ICL_V1_INSTRUCTIONS if augmentation.icl else "",
    ))


def plan_schema() -> dict[str, Any]:
    return {
        "type": "array", "minItems": 1, "maxItems": MAX_PLAN_STEPS,
        "items": {"type": "string", "minLength": 1, "maxLength": MAX_PLAN_STEP_CHARACTERS},
    }


__all__ = [
    "AnswerAugmentation",
    "HierarchicalRAGAnswerProfile",
    "IclGate",
    "PLAN_SOLVE_TYPES",
    "PlanSolveGate",
    "RelationMapGate",
    "augmentation_instructions",
    "build_evidence_map",
    "build_graph_v3_map",
    "build_relation_map",
    "plan_schema",
]

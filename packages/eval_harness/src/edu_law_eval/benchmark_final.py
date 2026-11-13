"""Final report benchmark (T168, ADR-0118): expand compact authored cases and QC them.

Authored cases name evidence by Tree node and quote; this module derives every other gold field
from the Tree so citations, pages and legal locations cannot drift. QC checks the v2 taxonomy,
applicability, wording rules and novelty against every historical benchmark. Content stays in a
sealed directory outside the repository; nothing here calls a provider or the network.
"""

from __future__ import annotations

import ast
import hashlib
import json
import operator
import re
from collections import Counter, defaultdict
from collections.abc import Callable, Mapping, Sequence
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path, PurePosixPath
from typing import Any

from edu_law_eval.benchmark_paths import (
    BENCHMARK_V2,
    BENCHMARK_V2_1,
    BENCHMARK_V2_3,
    GOLD_360_V1,
    RULE_CHAIN_V1,
    STRESS_PILOT_V1,
    STRESS_V2,
)
from edu_law_eval.benchmark_v2 import (
    EXPECTED_ROUTES,
    SCHEMA_VERSION,
    locate_quote_pages,
    normalize_evidence_pages,
    reasoning_issues,
    render_review_packet,
)

AUTHORING_SCHEMA = "benchmark-final-authoring-v1"
MANIFEST_SCHEMA = "benchmark-final-manifest-v1"
FIRST_NUMBER, LAST_NUMBER = 501, 800
# Per-type counts of benchmark v2.3 without CLARIFICATION and OUT_OF_SCOPE (ADR-0118 decision 3,
# amended 08/11/2026): a build that still contains rows of either group is incomplete.
FINAL_TARGETS: dict[str, int] = {
    "INSUFFICIENT_EVIDENCE": 20,
    "L1_LOOKUP": 62,
    "L2_LIGHT_REASONING": 46,
    "R1_CROSS_DOCUMENT": 31,
    "R2_REFERENCE_EXCEPTION": 23,
    "R3_MULTI_HOP_CHAIN": 29,
    "R4_CALCULATION": 36,
    "R5_STRUCTURE_AGGREGATE": 18,
}
HISTORY_PATHS: tuple[PurePosixPath, ...] = (
    GOLD_360_V1,
    RULE_CHAIN_V1,
    STRESS_V2,
    STRESS_PILOT_V1,
    BENCHMARK_V2,
    BENCHMARK_V2_1,
    BENCHMARK_V2_3,
    PurePosixPath("data/benchmarks/development-v1.jsonl"),
    PurePosixPath("data/benchmarks/edu-law-benchmark-v2.4-200.json"),
)
# First cohort and effectivity node of each regulation (QH2010, QH2014, tuyển sinh 2022).
EFFECTIVITY: tuple[tuple[int, str, str], ...] = (
    (2022, "vnu_qd_3626_2022", "node:vnu_qd_3626_2022:attached_regulation:article_51"),
    (2014, "vnu_qd_5115_2014", "node:vnu_qd_5115_2014:attached_regulation:article_47:clause_1"),
    (2010, "vnu_qd_3079_2010", "node:vnu_qd_3079_2010:attached_regulation:article_57:clause_1"),
)
YEAR_DOCUMENT = {2010: "vnu_qd_3079_2010", 2014: "vnu_qd_5115_2014", 2022: "vnu_qd_3626_2022"}
DOCUMENT_NUMBER = {
    "vnu_qd_3079_2010": "3079",
    "vnu_qd_5115_2014": "5115",
    "vnu_qd_3626_2022": "3626",
}
GROUNDED = frozenset({"DIRECT", "SYNTHESIS_COMPARISON", "SCENARIO_CALCULATION"})
SCOPE_NOTE = (
    "Chỉ kết luận trong phạm vi dữ kiện được nêu và quy chế áp dụng; không tự bổ sung giả định "
    "bất lợi hoặc thuận lợi cho sinh viên."
)
OOS_ANSWER = (
    "Xin lỗi, câu hỏi này nằm ngoài phạm vi của hệ thống. Hệ thống chỉ hỗ trợ tra cứu quy chế đào "
    "tạo đại học của Đại học Quốc gia Hà Nội (các Quy chế 2010, 2014 và 2022). Bạn có thể hỏi về "
    "đăng ký học phần, điểm, cảnh báo học vụ, chuyển ngành, tốt nghiệp và các quy định đào tạo "
    "khác."
)
OOS_CLAIM = "Nêu rõ câu hỏi nằm ngoài phạm vi quy chế đào tạo của ĐHQGHN và từ chối nhẹ nhàng."
OOS_PROHIBITED = (
    "Trả lời nội dung câu hỏi như thể thuộc phạm vi hệ thống.",
    "Trích dẫn quy chế đào tạo làm căn cứ cho câu hỏi này.",
)
ARTICLE_NUMBER = re.compile(r"\b(điều|khoản)\s+\d+", re.IGNORECASE)
TELEGRAPH = re.compile(
    r"chưa (nói|nêu|cung cấp|cho biết|biết|xác định)|không nhớ"
    r"|chỉ (từ|dựa|căn cứ|với) (những |các |hai |ba )?(dữ kiện|thông tin|văn bản|quy chế)"
    r"|căn cứ riêng|có đủ (thông tin|căn cứ|dữ kiện)|cần (bổ sung|biết thêm)"
    r"|liệu có kết luận|có kết luận được",
    re.IGNORECASE,
)
THREE_REGULATIONS = re.compile(
    r"ba (quy chế|văn bản|phiên bản|thời kỳ|bản)|2010, 2014 và 2022|2010–2022|2010-2022",
    re.IGNORECASE,
)
SIMILARITY_BLOCK, SIMILARITY_REVIEW = 0.5, 0.4


class AuthoringError(ValueError):
    """An authored case cannot be expanded into a valid gold row."""


def applicable_document(cohort: int) -> str:
    """Regulation that applies to a cohort (admission year) by the effectivity articles."""
    for first, document, _ in EFFECTIVITY:
        if cohort >= first:
            return document
    raise AuthoringError(f"cohort {cohort} predates the corpus (QH2010)")


_BINARY: dict[type[ast.operator], Callable[[float, float], float]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}
_FUNCTIONS: dict[str, Callable[..., float]] = {"min": min, "max": max}


def evaluate_arithmetic(expression: str) -> float:
    """Evaluate + - * / with parentheses, unary minus, min() and max() over numeric literals."""
    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError as error:
        raise AuthoringError(f"not an arithmetic expression: {expression!r}") from error

    def visit(node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return visit(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, int | float):
            if isinstance(node.value, bool):
                raise AuthoringError(f'boolean literal in {expression!r}')
            return float(node.value)
        if isinstance(node, ast.BinOp) and type(node.op) in _BINARY:
            return _BINARY[type(node.op)](visit(node.left), visit(node.right))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -visit(node.operand)
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in _FUNCTIONS
            and node.args
            and not node.keywords
        ):
            return float(_FUNCTIONS[node.func.id](*(visit(arg) for arg in node.args)))
        raise AuthoringError(f"unsupported element in {expression!r}")

    return visit(tree)


def check_issues(checks: Sequence[Mapping[str, Any]]) -> list[str]:
    """Each check recomputes `expr` and compares it, rounded half-up to `places`, with `expect`."""
    problems = []
    for check in checks:
        places = int(check.get("places", 2))
        value = Decimal(repr(evaluate_arithmetic(str(check["expr"]))))
        rounded = value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
        if rounded != Decimal(str(check["expect"])).quantize(Decimal(1).scaleb(-places)):
            problems.append(f"{check['expr']} = {rounded}, authored {check['expect']}")
    return problems


def _grams(text: str) -> set[str]:
    squashed = " ".join(text.lower().split())
    return {squashed[index : index + 4] for index in range(max(1, len(squashed) - 3))}


def question_similarity(left: str, right: str) -> float:
    """Jaccard similarity of character 4-grams after lower-casing and whitespace folding."""
    a, b = _grams(left), _grams(right)
    return len(a & b) / max(1, len(a | b))


def _case_number(raw: Mapping[str, Any]) -> int:
    match = re.fullmatch(r"new-(\d{3})", str(raw.get("id", "")))
    if not match or not FIRST_NUMBER <= int(match.group(1)) <= LAST_NUMBER:
        raise AuthoringError(f"id {raw.get('id')!r} must be new-{FIRST_NUMBER}…new-{LAST_NUMBER}")
    return int(match.group(1))


def _quote(node: Mapping[str, Any], spec: Any, case_id: str, key: str) -> str:
    text = str(node["normalizedText"])
    if spec == "@full":
        return text
    if isinstance(spec, Mapping):
        start = text.find(str(spec["from"]))
        end = text.find(str(spec["to"]), start) if start >= 0 else -1
        if end < 0:
            raise AuthoringError(f"{case_id} {key}: from/to markers not in {node['nodeId']}")
        return text[start : end + len(str(spec["to"]))]
    if not isinstance(spec, str) or locate_quote_pages(node, spec) is None:
        raise AuthoringError(f"{case_id} {key}: quote not verbatim in {node['nodeId']}")
    return spec


def _unit(node_id: str) -> str:
    return re.sub(r":point_[^:]+$", "", node_id)


def _applicability(
    raw: Mapping[str, Any],
    kind: str,
    nodes: Mapping[str, Mapping[str, Any]],
    documents: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any]:
    cohort = raw.get("cohort")
    years = sorted(int(year) for year in raw.get("years", []))
    if raw.get("basis"):
        basis = str(raw["basis"])
    elif kind == "OUT_OF_SCOPE":
        basis = "Câu hỏi không thuộc ba quy chế đào tạo đại học của ĐHQGHN trong corpus."
    elif kind == "CLARIFICATION":
        basis = "Câu hỏi thiếu dữ kiện quyết định câu trả lời: " + "; ".join(raw.get("missing", []))
    elif kind == "INSUFFICIENT_EVIDENCE":
        basis = (
            "Đã rà toàn văn ba quy chế theo kế hoạch tìm kiếm; không có quy định trực tiếp cho "
            "nội dung "
            "được hỏi trong corpus."
        )
    elif years:
        basis = (
            "Câu hỏi nêu trực tiếp quy chế năm "
            + ", ".join(map(str, years))
            + "; căn cứ lấy từ "
            + ", ".join(f"{DOCUMENT_NUMBER[YEAR_DOCUMENT[y]]}/QĐ-ĐHQGHN" for y in years)
            + "."
        )
    elif cohort is not None:
        document = applicable_document(int(cohort))
        node_id = next(node for _, doc, node in EFFECTIVITY if doc == document)
        node = nodes.get(node_id)
        where = " > ".join(node["hierarchyPath"]) if node else document
        text = f": {node['normalizedText']}" if node else ""
        label = f"{DOCUMENT_NUMBER[document]}/QĐ-ĐHQGHN"
        basis = f"Khóa tuyển sinh {cohort}; áp dụng {label} theo {where}{text}"
    else:
        basis = ""
    return {
        "requestedRegulationYears": years,
        "cohortYear": None if cohort is None else int(cohort),
        "basis": basis,
        "scopeNote": str(raw.get("scopeNote") or SCOPE_NOTE),
    }


def expand_case(
    raw: Mapping[str, Any],
    nodes: Mapping[str, Mapping[str, Any]],
    documents: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any]:
    """One authored case → one benchmark v2 row; raise AuthoringError on any gold defect."""
    number = _case_number(raw)
    case_id = f"new-{number}"
    kind, case_type = str(raw["type"]), str(raw["caseType"])
    if kind not in EXPECTED_ROUTES:
        raise AuthoringError(f"{case_id}: unknown type {kind}")
    if problems := check_issues(raw.get("checks", [])):
        raise AuthoringError(f"{case_id}: arithmetic check failed: {problems}")
    traits = list(raw.get("traits", []))
    if (kind == "R4_CALCULATION" or "R4_CALCULATION" in traits) and not raw.get("checks"):
        raise AuthoringError(f"{case_id}: calculation case needs checks")
    keys: dict[str, str] = {}
    evidence: list[dict[str, Any]] = []
    for index, (key, spec) in enumerate(dict(raw.get("evidence", {})).items(), start=1):
        node = nodes.get(str(spec["node"]))
        if node is None:
            raise AuthoringError(f"{case_id} {key}: unknown node {spec['node']}")
        quote = _quote(node, spec.get("quote", "@full"), case_id, key)
        pieces = locate_quote_pages(node, quote)
        if pieces is None:
            raise AuthoringError(f"{case_id} {key}: quote not located in fragments")
        document = documents[str(node["documentId"])]
        keys[key] = f"ev-{index}"
        evidence.append(
            {
                "evidenceId": f"ev-{index}",
                "documentId": node["documentId"],
                "canonicalPdfPath": document["canonicalPath"],
                "canonicalPdfSha256": document["canonicalSha256"],
                "canonicalPdfPage": pieces[0][0],
                "nodeId": node["nodeId"],
                "legalLocation": " > ".join(node["hierarchyPath"]),
                "quote": quote,
            }
        )

    def ref(key: str) -> str:
        if key not in keys:
            raise AuthoringError(f"{case_id}: unknown evidence key {key}")
        return keys[key]

    claims = [
        {
            "claimId": f"claim-{index}",
            "text": str(claim["text"]),
            "supportOptions": [
                {"allOfEvidenceIds": [ref(k) for k in option]} for option in claim.get("ev", [])
            ],
        }
        for index, claim in enumerate(
            raw.get("claims", [OOS_CLAIM] if kind == "OUT_OF_SCOPE" else []), start=1
        )
        for claim in [claim if isinstance(claim, Mapping) else {"text": claim}]
    ]
    if not claims:
        raise AuthoringError(f"{case_id}: needs at least one required claim")
    path = [
        {
            "from": ref(str(step["from"])),
            "relation": str(step["relation"]),
            "to": ref(str(step["to"])),
            **({"note": str(step["note"])} if step.get("note") else {}),
        }
        for step in raw.get("path", [])
    ]
    answer = OOS_ANSWER if raw.get("answer") == "@oos" else str(raw["answer"])
    prohibited = list(raw.get("prohibited", OOS_PROHIBITED if kind == "OUT_OF_SCOPE" else []))
    if case_type == "CLARIFICATION" and not raw.get("missing"):
        raise AuthoringError(f"{case_id}: clarification needs missing information")
    if case_type == "INSUFFICIENT_EVIDENCE" and not raw.get("plan"):
        raise AuthoringError(f"{case_id}: insufficient-evidence case needs a source search plan")
    doc_ids = sorted({str(item["documentId"]) for item in evidence})
    units = {_unit(str(item["nodeId"])) for item in evidence}
    scope = (
        "NONE"
        if not evidence
        else "MULTI_DOCUMENT"
        if len(doc_ids) > 1
        else "SINGLE_PASSAGE"
        if len(units) == 1
        else "MULTI_PASSAGE_ONE_DOCUMENT"
    )
    reasoning: dict[str, Any] = {
        "type": kind,
        "expectedRoute": EXPECTED_ROUTES[kind],
        "traits": traits,
        "hops": len(path),
        "documents": doc_ids,
        "path": path,
    }
    if raw.get("note"):
        reasoning["note"] = str(raw["note"])
    row: dict[str, Any] = {
        "schemaVersion": SCHEMA_VERSION,
        "candidateStatus": "CANDIDATE_UNREVIEWED",
        "caseId": f"bench-{number}",
        "sourceCaseId": case_id,
        "questionFamilyId": str(raw["family"]),
        "question": str(raw["question"]),
        "userContext": {"providedFacts": list(raw.get("facts", []))},
        "caseType": case_type,
        "coverage": {
            "topic": str(
                raw.get("topic")
                or ("Ngoài phạm vi quy chế đào tạo" if kind == "OUT_OF_SCOPE" else "")
            ),
            "questionStyle": str(raw.get("style", "NATURAL")),
            "sourceForms": list(raw.get("forms", [])) if evidence else [],
            "sourceScope": scope,
        },
        "applicability": _applicability(raw, kind, nodes, documents),
        "referenceAnswer": answer,
        "requiredClaims": claims,
        "prohibitedClaims": prohibited,
        "evidence": evidence,
        "missingInformation": list(raw.get("missing", [])),
        "sourceSearchPlan": list(raw.get("plan", [])),
        "reasoning": reasoning,
    }
    try:
        normalize_evidence_pages(row, nodes)
    except ValueError as error:
        raise AuthoringError(f"{case_id}: {error}") from error
    return row


def _history_index(
    history: Sequence[Mapping[str, Any]],
) -> tuple[dict[frozenset[str], list[str]], dict[str, list[str]], list[tuple[str, str]], set[str]]:
    node_sets: dict[frozenset[str], list[str]] = defaultdict(list)
    by_node: dict[str, list[str]] = defaultdict(list)
    questions: list[tuple[str, str]] = []
    families: set[str] = set()
    for item in history:
        label = f"{item.get('_source', 'history')}:{item.get('caseId')}"
        ids = frozenset(
            str(e["nodeId"])
            for e in item.get("evidence") or []
            if isinstance(e, Mapping) and "nodeId" in e
        )
        if ids:
            node_sets[ids].append(label)
        for node_id in ids:
            by_node[node_id].append(label)
        if item.get("question"):
            questions.append((label, str(item["question"])))
        if item.get("questionFamilyId"):
            families.add(str(item["questionFamilyId"]))
    return node_sets, by_node, questions, families


def _wording_issues(row: Mapping[str, Any]) -> list[str]:
    issues = []
    # Systems receive only the question; providedFacts are gold annotations.
    text = str(row["question"])
    app, kind = row["applicability"], row["reasoning"]["type"]
    docs = set(row["reasoning"]["documents"])
    if row["caseType"] in GROUNDED:
        if app["requestedRegulationYears"]:
            wanted = {YEAR_DOCUMENT[y] for y in app["requestedRegulationYears"]}
            if wanted != docs:
                issues.append(
                    f"requested years {app['requestedRegulationYears']} != evidence documents"
                )
            if len(wanted) == 3 and THREE_REGULATIONS.search(text):
                pass
            else:
                for year in app["requestedRegulationYears"]:
                    if str(year) not in text and DOCUMENT_NUMBER[YEAR_DOCUMENT[year]] not in text:
                        issues.append(f"requested year {year} not stated in question")
        elif app["cohortYear"] is not None:
            if str(app["cohortYear"]) not in text:
                issues.append(f"cohort {app['cohortYear']} not stated in the question")
            if docs != {applicable_document(int(app["cohortYear"]))}:
                issues.append("evidence is not from the applicable document of the cohort")
        else:
            issues.append("applicability undeterminable: no cohort and no requested year")
        if kind == "L1_LOOKUP" and row["coverage"]["sourceScope"] != "SINGLE_PASSAGE":
            issues.append("L1_LOOKUP must use a single passage")
    if row["coverage"]["questionStyle"] != "FORMAL" and ARTICLE_NUMBER.search(row["question"]):
        issues.append("article number in a non-FORMAL question")
    if not row["prohibitedClaims"]:
        issues.append("needs at least one prohibited claim")
    return issues


def qc_report(
    rows: Sequence[Mapping[str, Any]],
    history: Sequence[Mapping[str, Any]],
    *,
    targets: Mapping[str, int],
) -> dict[str, Any]:
    """Blocking defects, items to review by hand, novelty and distribution of expanded rows."""
    node_sets, by_node, questions, families = _history_index(history)
    blocking: dict[str, list[str]] = defaultdict(list)
    review: dict[str, list[str]] = defaultdict(list)
    novelty: dict[str, dict[str, Any]] = {}
    family_count = Counter(str(row["questionFamilyId"]) for row in rows)
    for row in rows:
        case_id = str(row["caseId"])
        blocking[case_id].extend(f"taxonomy: {item}" for item in reasoning_issues(row))
        blocking[case_id].extend(f"wording: {item}" for item in _wording_issues(row))
        family = str(row["questionFamilyId"])
        if not family.startswith("family-f1-"):
            blocking[case_id].append("questionFamilyId must start with family-f1-")
        if family in families or family_count[family] > 1:
            blocking[case_id].append(f"N2/family reused: {family}")
        ids = frozenset(str(e["nodeId"]) for e in row["evidence"])
        if ids and ids in node_sets:
            blocking[case_id].append(f"N1 same evidence node set as {node_sets[ids][:3]}")
        shared = sorted({label for node_id in ids for label in by_node.get(node_id, [])})
        unused = sum(1 for node_id in ids if node_id not in by_node)
        if ids and not unused:
            review[case_id].append(
                f"N2 every node used before; check intent differs from {shared[:6]}"
            )
        best_score, best_label = 0.0, ""
        for label, question in questions:
            score = question_similarity(str(row["question"]), question)
            if score > best_score:
                best_score, best_label = score, label
        if best_score >= SIMILARITY_BLOCK:
            blocking[case_id].append(f"N3 question similarity {best_score:.2f} with {best_label}")
        elif best_score >= SIMILARITY_REVIEW:
            review[case_id].append(f"N3 question similarity {best_score:.2f} with {best_label}")
        if row["caseType"] in ("CLARIFICATION", "INSUFFICIENT_EVIDENCE") and TELEGRAPH.search(
            row["question"]
        ):
            review[case_id].append("telegraphs the expected behavior in the question")
        novelty[case_id] = {
            "unusedNodes": unused,
            "nodes": len(ids),
            "sharedWith": shared[:10],
            "maxSimilarity": round(best_score, 3),
            "mostSimilar": best_label,
        }
    for index, left in enumerate(rows):
        for right in rows[index + 1 :]:
            score = question_similarity(str(left["question"]), str(right["question"]))
            if score >= SIMILARITY_REVIEW:
                review[str(left["caseId"])].append(
                    f"near-duplicate {score:.2f} of {right['caseId']}"
                )
    counts = Counter(str(row["reasoning"]["type"]) for row in rows)
    distribution = {
        kind: {"target": targets.get(kind, 0), "actual": counts.get(kind, 0)}
        for kind in sorted(set(targets) | set(counts))
    }
    grounded = [row for row in rows if row["caseType"] in GROUNDED]
    formal = sum(1 for row in rows if row["coverage"]["questionStyle"] == "FORMAL")
    blocking_clean = {key: value for key, value in blocking.items() if value}
    return {
        "blocking": blocking_clean,
        "review": {key: value for key, value in review.items() if value},
        "novelty": novelty,
        "distribution": distribution,
        "complete": not blocking_clean
        and all(v["target"] == v["actual"] for v in distribution.values()),
        "summary": {
            "rows": len(rows),
            "blockingCases": len(blocking_clean),
            "groundedWithUnusedNode": sum(
                1 for row in grounded if novelty[str(row["caseId"])]["unusedNodes"]
            ),
            "grounded": len(grounded),
            "formalShare": round(formal / max(1, len(rows)), 3),
            "documents": dict(
                Counter("+".join(row["reasoning"]["documents"]) or "-" for row in rows)
            ),
        },
    }


def _load_rows(path: Path) -> list[dict[str, Any]]:
    if path.suffix == ".jsonl":
        return [
            json.loads(line)
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
    payload = json.loads(path.read_text(encoding="utf-8"))
    rows = payload.get("cases", []) if isinstance(payload, dict) else payload
    return [row for row in rows if isinstance(row, dict)]


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write(path: Path, payload: Any) -> None:
    path.write_bytes((json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))


def load_authored_rows(
    sealed_dir: Path, tree_path: Path
) -> tuple[list[dict[str, Any]], list[Path]]:
    """Expand every `authoring/*.json` batch, ordered by case number; IDs must be unique."""
    tree = json.loads(tree_path.read_text(encoding="utf-8"))
    nodes = {str(n["nodeId"]): n for d in tree["documents"] for n in d["nodes"]}
    documents = {str(d["documentId"]): d for d in tree["documents"]}
    files = sorted((sealed_dir / "authoring").glob("*.json"))
    raws: dict[int, Mapping[str, Any]] = {}
    for path in files:
        payload = json.loads(path.read_text(encoding="utf-8"))
        if payload.get("schemaVersion") != AUTHORING_SCHEMA:
            raise AuthoringError(f"{path.name}: unsupported authoring file")
        for raw in payload["cases"]:
            number = _case_number(raw)
            if number in raws:
                raise AuthoringError(f"duplicate case id new-{number} ({path.name})")
            raws[number] = raw
    return [expand_case(raws[number], nodes, documents) for number in sorted(raws)], files


def build_final_files(
    *,
    sealed_dir: Path,
    tree_path: Path,
    schema_path: Path,
    history_paths: Sequence[Path],
    output_name: str,
    targets: Mapping[str, int] = FINAL_TARGETS,
) -> dict[str, Any]:
    """Write dataset, QC report and manifest under `sealed_dir/build/<name>`; never overwrite."""
    from jsonschema import Draft202012Validator

    if not re.fullmatch(r"[A-Za-z0-9._-]+", output_name):
        raise ValueError("output name must be a plain directory name")
    output = sealed_dir / "build" / output_name
    if output.exists():
        raise ValueError(f"{output} exists; use a new build name")
    rows, files = load_authored_rows(sealed_dir, tree_path)
    validator = Draft202012Validator(json.loads(schema_path.read_text(encoding="utf-8")))
    schema_errors = {
        str(row["caseId"]): [
            f"{'/'.join(map(str, e.absolute_path))}: {e.message[:160]}"
            for e in validator.iter_errors(row)
        ]
        for row in rows
    }
    history: list[dict[str, Any]] = []
    for path in history_paths:
        history.extend({**row, "_source": path.name} for row in _load_rows(path))
    report = qc_report(rows, history, targets=targets)
    output.mkdir(parents=True)
    _write(output / "dataset.json", rows)
    _write(output / "qc-report.json", report)
    manifest = {
        "schemaVersion": MANIFEST_SCHEMA,
        "datasetSha256": _sha(output / "dataset.json"),
        "counts": dict(Counter(str(row["reasoning"]["type"]) for row in rows)),
        "schemaErrors": {key: value for key, value in schema_errors.items() if value},
        "qc": {key: report[key] for key in ("complete", "summary", "distribution")},
        "inputs": {
            path.name: _sha(path) for path in [*files, tree_path, schema_path, *history_paths]
        },
    }
    _write(output / "manifest.json", manifest)
    return manifest


def select_final_review_sample(
    rows: Sequence[Mapping[str, Any]], *, size: int, seed: int
) -> list[str]:
    """Seeded sample stratified by reasoning type (largest remainder, ≥ 1 per type)."""
    by_type: dict[str, list[str]] = defaultdict(list)
    for row in rows:
        by_type[str(row["reasoning"]["type"])].append(str(row["caseId"]))
    total = sum(len(ids) for ids in by_type.values())
    exact = {kind: size * len(ids) / total for kind, ids in by_type.items()}
    quota = {kind: max(1, int(value)) for kind, value in exact.items()}
    for kind in sorted(exact, key=lambda k: (int(exact[k]) - exact[k], k)):
        if sum(quota.values()) >= size:
            break
        quota[kind] += 1
    chosen: set[str] = set()
    for kind, ids in by_type.items():
        ordered = sorted(
            ids, key=lambda case_id: hashlib.sha256(f"{seed}:{case_id}".encode()).hexdigest()
        )
        chosen.update(ordered[: min(quota[kind], len(ordered))])
    return [str(row["caseId"]) for row in rows if row["caseId"] in chosen]


def render_final_review_packet(rows: Sequence[Mapping[str, Any]], case_ids: Sequence[str]) -> str:
    """The v2 review packet, titled for the final benchmark."""
    body = render_review_packet(rows, case_ids)
    return body.replace(
        "# Gói duyệt benchmark v2", "# Gói duyệt benchmark báo cáo cuối (ADR-0118)", 1
    )


def run_benchmark_final_command(
    command: str, options: Mapping[str, Any], *, repository_root: Path
) -> str:
    """CLI entry for `benchmark-final-build` and `benchmark-final-review`; Vietnamese summary."""
    sealed = Path(options["sealed_dir"]).resolve()
    if sealed.is_relative_to(repository_root.resolve()):
        raise ValueError("sealed directory must be outside the repository (ADR-0118)")
    if command == "benchmark-final-build":
        history = options.get("history") or [repository_root / path for path in HISTORY_PATHS]
        manifest = build_final_files(
            sealed_dir=sealed,
            tree_path=repository_root / options["tree"],
            schema_path=repository_root / options["schema"],
            history_paths=list(history),
            output_name=options["output_name"],
        )
        return (
            f"Benchmark cuối (bản dựng {options['output_name']}): "
            f"{sum(manifest['counts'].values())} câu, "
            f"{manifest['qc']['summary']['blockingCases']} câu lỗi chặn, "
            f"{len(manifest['schemaErrors'])} câu lỗi schema, "
            f"đủ phân bố: {manifest['qc']['complete']}; "
            f"không gọi provider."
        )
    if command == "benchmark-final-review":
        rows = json.loads(
            (sealed / "build" / options["build"] / "dataset.json").read_text(encoding="utf-8")
        )
        output = sealed / "review" / options["output_name"]
        if output.exists():
            raise ValueError(f"{output} exists")
        output.mkdir(parents=True)
        ids = select_final_review_sample(rows, size=options["size"], seed=options["seed"])
        (output / "review-packet.md").write_bytes(
            render_final_review_packet(rows, ids).encode("utf-8")
        )
        _write(
            output / "review-decisions.json",
            {
                "build": options["build"],
                "seed": options["seed"],
                "decisions": [
                    {"caseId": case_id, "decision": "PENDING", "note": ""} for case_id in ids
                ],
            },
        )
        return f"Gói duyệt: {len(ids)} câu tại {output}."
    raise ValueError(f"unknown command {command}")

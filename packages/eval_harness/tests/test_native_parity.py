from edu_law_eval.native_baselines import NativeHit
from edu_law_eval.native_parity import compare_case, compare_run


def _hit(chunk_id: str, score: float) -> NativeHit:
    return NativeHit(chunk_id, "t", "s.md", {"document_id": "vnu_qd_3626_2022"}, score)


def _row(method: str, ids: list[tuple[str, float]], status: str = "READY") -> dict[str, object]:
    return {"caseId": "c1", "method": method, "status": status, "question": "Hỏi?",
            "rawNativeCandidates": [{"chunkId": i, "score": s} for i, s in ids]}


def test_case_passes_only_with_same_order_and_scores_within_tolerance() -> None:
    saved = _row("B2_HYBRID", [("a", 0.5), ("b", 0.4)])
    assert compare_case(saved, [_hit("a", 0.50001), _hit("b", 0.4)])["pass"]
    assert not compare_case(saved, [_hit("b", 0.4), _hit("a", 0.5)])["pass"]
    assert not compare_case(saved, [_hit("a", 0.6), _hit("b", 0.4)])["pass"]


def test_run_requests_the_saved_breadth_and_skips_non_ready_rows() -> None:
    calls: list[tuple[str, str, int]] = []

    def retrieve(method: str, question: str, top_k: int) -> list[NativeHit]:
        calls.append((method, question, top_k))
        return [_hit("a", 0.5), _hit("b", 0.4)]

    rows = [_row("B2_HYBRID", [("a", 0.5), ("b", 0.4)]),
            _row("B3_GRAPH", [("a", 0.5), ("b", 0.4)]),
            _row("B3_GRAPH", [], status="ERROR"),
            _row("B1_DENSE", [("a", 0.5)])]
    report = compare_run(rows, retrieve)
    assert report["status"] == "PASS"
    assert calls == [("B2_HYBRID", "Hỏi?", 2), ("B3_GRAPH", "Hỏi?", 2)]
    assert "B1_DENSE" not in report


def test_run_fails_when_any_case_differs() -> None:
    rows = [_row("B2_HYBRID", [("a", 0.5)]), _row("B3_GRAPH", [("a", 0.5)])]
    report = compare_run(rows, lambda m, q, k: [_hit("z", 0.5)])
    assert report["status"] == "FAIL"
    assert report["B2_HYBRID"]["failures"][0]["caseId"] == "c1"

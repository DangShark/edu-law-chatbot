import pytest
from edu_law_eval.support_confirmation import fused_support_evidence, summarize_support_confirmation
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod


def unit(node):
    return Evidence(node_id=node, document_id="doc", text="Unchanged source text",
                    hierarchy_path=("Article",), page_start=1, page_end=1,
                    score=1, retrieval_methods=(RetrievalMethod.DENSE,))


def test_counterfactual_restores_only_actual_input_order():
    a, b = unit("a"), unit("b")
    assert fused_support_evidence((b, a), {
        "requirementSupport": {"inputEvidenceIds": ["a", "b"]}
    }) == (a, b)
    assert fused_support_evidence((b, a), {}) == (b, a)


@pytest.mark.parametrize("ids", [["a"], ["a", "a"], ["a", "unknown"]])
def test_counterfactual_refuses_changed_or_duplicate_evidence(ids):
    with pytest.raises(ValueError, match="input evidence"):
        fused_support_evidence((unit("a"), unit("b")), {
            "requirementSupport": {"inputEvidenceIds": ids}
        })


def record(method, score=1, before=0.5, status="RETRIEVED"):
    value = {"recallAt5": score, "mrrAt5": score, "finalContextRecall": 1}
    baseline = {"recallAt5": before, "mrrAt5": before, "finalContextRecall": 1}
    return {"caseId": "case", "variant": method, "status": status,
            "score": None if status == "ERROR" else value,
            "supportCounterfactual": {"score": None if status == "ERROR" else baseline},
            "trace": {"providerCalls": []}}


def test_confirmation_requires_full_denominator_and_zero_errors():
    rows = [record(m) for m in ("HIERARCHICAL_RAG_ONLY", "ADAPTIVE", "HYBRID_ONLY")]
    result = summarize_support_confirmation(rows, expected_grounded_count=1)
    assert result["gatePassed"] is True
    assert result["paired"]["ADAPTIVE"]["recallAt5"]["meanDelta"] == 0.5
    assert not summarize_support_confirmation(rows, expected_grounded_count=2)["gatePassed"]
    rows[1] = record("ADAPTIVE", status="ERROR")
    result = summarize_support_confirmation(rows, expected_grounded_count=1)
    assert not result["gatePassed"] and result["errorCount"] == 1
    assert result["paired"]["ADAPTIVE"]["recallAt5"]["count"] == 0


def test_confirmation_nongrounded_not_scored_and_full_loss_blocks_gate():
    rows = [record(m) for m in ("HIERARCHICAL_RAG_ONLY", "ADAPTIVE", "HYBRID_ONLY")]
    rows[0]["score"]["finalContextRecall"] = 0.5
    rows.append({**record("ADAPTIVE"), "caseId": "na", "score": None,
                 "supportCounterfactual": {"score": None}})
    result = summarize_support_confirmation(rows, expected_grounded_count=1)
    assert result["fullContextLossCount"] == 1 and not result["gatePassed"]

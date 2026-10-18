import asyncio
import json

import pytest
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.workflow.contracts import QuestionContext, VerificationStatus
from edu_law_rag.workflow.verification import CitationVerifier
from test_verification import FakeSources, _draft, _evidence


def _verify(second_source, *, relevant=True, covered=True, first_source=None):
    first_source = first_source or _evidence()[0]

    class SelectedSources(FakeSources):
        def resolve(self, node_id):
            return super().resolve(node_id).model_copy(update={"excerpt": first_source.text})

    provider = FakeJsonChatProvider(model="fake", responses=(
        json.dumps({
            "claims": [{"supported": True}], "complete": True,
            "applicable": True, "granular": True,
        }),
        json.dumps({
            "evidenceAudit": [
                {"evidenceId": "E1", "relevant": True, "covered": True},
                {"evidenceId": "E2", "relevant": relevant, "covered": covered},
            ], "consistent": True, "applicable": True,
        }),
    ))
    return asyncio.run(CitationVerifier(provider, SelectedSources()).verify(
        "Quy tắc nào áp dụng cho trường hợp này?", QuestionContext(),
        (first_source, second_source), _draft(),
    ))


def test_relevant_uncited_source_cannot_be_covered_by_model_assertion():
    exception = _evidence()[0].model_copy(update={
        "node_id": "exception-node",
        "text": "Ngoại lệ: điều kiện riêng làm thay đổi kết luận của quy tắc chung.",
    })

    result = _verify(exception)

    assert result.status is VerificationStatus.FAIL
    assert result.deterministic_pass is True
    assert result.semantic_pass is False
    assert result.issues == ("INCOMPLETE_EVIDENCE", "UNCOVERED_RELEVANT_EVIDENCE:E2")


def test_distinct_siblings_sharing_parent_do_not_cover_each_other():
    first = _evidence()[0].model_copy(update={
        "covered_node_ids": ("shared-parent", "node-1"),
        "text": "Quy tắc chung áp dụng nếu các điều kiện được đáp ứng.",
    })
    sibling = first.model_copy(update={
        "node_id": "exception-sibling",
        "covered_node_ids": ("shared-parent", "exception-sibling"),
        "text": "Ngoại lệ ở điểm khác của cùng khoản làm thay đổi kết luận.",
    })

    result = _verify(sibling, first_source=first)

    assert result.status is VerificationStatus.FAIL
    assert result.issues == ("INCOMPLETE_EVIDENCE", "UNCOVERED_RELEVANT_EVIDENCE:E2")


@pytest.mark.parametrize("covered", [False, True])
def test_irrelevant_uncited_source_does_not_require_citation(covered):
    unrelated = _evidence()[0].model_copy(update={
        "node_id": "unrelated-node", "text": "Quy trình khác không liên quan đến câu hỏi.",
    })

    result = _verify(unrelated, relevant=False, covered=covered)

    assert result.status is VerificationStatus.PASS
    assert result.issues == ()


def test_exact_duplicate_source_is_covered_by_citation_under_another_label():
    first = _evidence()[0]

    result = _verify(first, first_source=first)

    assert result.status is VerificationStatus.PASS
    assert result.issues == ()

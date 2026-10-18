"""Replay rejects baseline drift and validates canonical evidence before scoring."""

import pytest
from edu_law_eval.saved_facet_selection import audit_reconstruction, fresh_gate


def test_exact_reconstruction_rejects_order_text_or_group_loss():
    expected = [
        {"nodeId": "a", "text": "condition", "coveredNodeIds": ["a", "point"]},
        {"nodeId": "b", "text": "exception", "coveredNodeIds": ["b"]},
    ]
    audit_reconstruction(expected, expected)
    for changed in (
        list(reversed(expected)),
        expected[:1],
        [{**expected[0], "text": "changed"}, expected[1]],
    ):
        with pytest.raises(ValueError, match="exact"):
            audit_reconstruction(expected, changed)


def test_gate_needs_adaptive_gain_without_book_or_full_context_loss():
    assert fresh_gate(0.01, 0, 0)
    assert not fresh_gate(0, 0.01, 0)
    assert not fresh_gate(0.01, -0.01, 0)
    assert not fresh_gate(0.01, 0.01, 1)

"""Read-only profiling captures the real ranker and restores the caller profiler."""

import sys

import pytest
from edu_law_eval.rank_stage_diagnostics import capture_locals, merge_rankings


def target(fail=False):
    dense_rank = ["a", "b"]
    if fail:
        raise ValueError("test failure")
    return dense_rank


def test_capture_does_not_change_output_and_restores_on_failure():
    with capture_locals(target, ("dense_rank",)) as observations:
        assert target() == ["a", "b"]
    assert observations[0]["dense_rank"] == ["a", "b"]
    assert sys.getprofile() is None
    with pytest.raises(ValueError, match="test failure"), capture_locals(target, ("dense_rank",)):
        target(True)
    assert sys.getprofile() is None


def test_existing_profiler_is_not_silently_replaced():
    def existing(*args):
        return None

    sys.setprofile(existing)
    try:
        with pytest.raises(ValueError, match="profiler"), capture_locals(target, ("dense_rank",)):
            target()
        assert sys.getprofile() is existing
    finally:
        sys.setprofile(None)


def test_merge_uses_same_unit_ids_without_letting_gold_select_them():
    assert merge_rankings([["a", "b"], ["b", "c"]]) == ["b", "a", "c"]

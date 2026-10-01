import math

import pytest
from edu_law_rag.graph.entities.gradient_vectors import cosine_distance, nearest_vectors


def test_cosine_is_scale_invariant_and_orders_nearest_with_stable_ties():
    candidates = (("a", (2.0, 0.0)), ("b", (0.0, 3.0)), ("c", (1.0, 0.0)))
    assert nearest_vectors((1.0, 0.0), candidates, 2) == (("a", 0.0), ("c", 0.0))
    assert cosine_distance((1.0, 0.0), (-1.0, 0.0)) == 2.0


@pytest.mark.parametrize(
    "left,right", [((0.0, 0.0), (1.0, 0.0)), ((1.0,), (1.0, 0.0)), ((math.nan, 1.0), (1.0, 0.0))]
)
def test_invalid_vectors_are_rejected(left, right):
    with pytest.raises(ValueError):
        cosine_distance(left, right)


def test_duplicate_candidate_ids_are_rejected():
    with pytest.raises(ValueError, match="duplicate"):
        nearest_vectors((1.0,), (("a", (1.0,)), ("a", (1.0,))), 1)

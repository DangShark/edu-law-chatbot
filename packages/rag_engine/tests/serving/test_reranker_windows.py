import pytest
from edu_law_rag.reranking.windows import token_windows


def test_long_passage_all_tokens_and_tail_are_scored():
    windows = token_windows(4300, width=2048, overlap=256)
    assert windows[0] == (0, 2048)
    assert windows[-1][1] == 4300
    covered = set().union(*(set(range(a, b)) for a, b in windows))
    assert covered == set(range(4300))
    assert all(b - a <= 2048 for a, b in windows)


def test_short_window_is_not_duplicated():
    assert token_windows(17, width=2048, overlap=256) == ((0, 17),)


@pytest.mark.parametrize("length,width,overlap", [(0, 8, 2), (10, 8, 8), (10, 8, -1), (10, 0, 0)])
def test_invalid_window_contract(length, width, overlap):
    with pytest.raises(ValueError):
        token_windows(length, width=width, overlap=overlap)

import pytest
from edu_law_eval.capability.judge_journal import JournalingProvider, JudgeCapReached
from edu_law_rag.providers.chat import ChatMessage, ProviderRequestError


class Counting:
    model = "counting"

    def __init__(self):
        self.calls = 0

    def complete_json(self, messages):
        self.calls += 1
        return f'{{"n": {self.calls}}}'


def msg(text):
    return (ChatMessage(role="system", content="s"), ChatMessage(role="user", content=text))


def test_replays_in_order_and_resumes_cap(tmp_path):
    live = Counting()
    first = JournalingProvider(live, tmp_path / "j.jsonl", 3)
    answers = [first.complete_json(msg("a")), first.complete_json(msg("a"))]
    assert answers == ['{"n": 1}', '{"n": 2}']
    replay = JournalingProvider(None, tmp_path / "j.jsonl", 3)
    # The n-th identical request gets the n-th recorded answer; a third one was never sent.
    assert [replay.complete_json(msg("a")), replay.complete_json(msg("a"))] == [
        '{"n": 1}', '{"n": 2}']
    with pytest.raises(ProviderRequestError):
        replay.complete_json(msg("a"))
    resumed = JournalingProvider(live, tmp_path / "j.jsonl", 3)
    assert resumed.calls == 2
    resumed.complete_json(msg("b"))
    with pytest.raises(JudgeCapReached):
        resumed.complete_json(msg("c"))
    assert live.calls == 3


def test_cap_is_not_a_provider_error():
    assert not issubclass(JudgeCapReached, ProviderRequestError)

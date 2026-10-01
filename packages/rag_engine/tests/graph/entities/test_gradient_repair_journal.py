import json

from edu_law_rag.graph.entities.gradient_journal import CallJournal
from edu_law_rag.graph.entities.gradient_repair_journal import RepairingCallJournal
from edu_law_rag.graph.entities.gradient_state import MergeChoice
from edu_law_rag.providers.chat import ChatMessage


class FencedThenJsonProvider:
    model = "DeepSeek-V4-Flash"

    def __init__(self):
        self.calls = 0

    def complete_json(self, messages):
        self.calls += 1
        payload = {
            "selectedEntityId": None,
            "canonicalName": None,
            "explanation": "Không có candidate trùng identity.",
        }
        raw = json.dumps(payload, ensure_ascii=False)
        return raw if "REPAIR_JSON_ONLY_V1" in messages[0].content else f"```json\n{raw}\n```"


def test_repair_journal_preserves_three_rejected_responses_then_uses_separate_call(tmp_path):
    provider = FencedThenJsonProvider()
    base = CallJournal(tmp_path / "base", provider, config_sha256="a" * 64)
    repair = CallJournal(tmp_path / "repair", provider, config_sha256="b" * 64)
    journal = RepairingCallJournal(base=base, repair=repair)
    messages = (
        ChatMessage(role="system", content="Return JSON."),
        ChatMessage(role="user", content="{}"),
    )

    result = journal.complete(messages, MergeChoice.model_validate_json)

    assert result.selected_entity_id is None
    assert provider.calls == 4
    assert len(list((tmp_path / "base").glob("*.response.json"))) == 3
    assert len(list((tmp_path / "repair").glob("*.response.json"))) == 1
    assert journal.calls == 4

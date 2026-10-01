from edu_law_rag.graph.entities.gradient_journal import CallJournal
from edu_law_rag.graph.entities.gradient_state import GradientState, resolve_source_unit
from edu_law_rag.graph.entities.gradient_synthesis import synthesize_descriptions
from test_gradient_state import Backend, mention, unit


class Provider:
    model = "DeepSeek-V4-Flash"
    calls = 0

    def complete_json(self, messages):
        self.calls += 1
        return '{"description":"A concise source-grounded description."}'


def test_only_merged_descriptions_use_llm_and_raw_state_remains_unchanged(tmp_path):
    state = resolve_source_unit(
        GradientState(), unit("a", mention("a", "Same")), document_id="doc", backend=Backend()
    )
    state = resolve_source_unit(
        state,
        unit("b", mention("b", "Same"), mention("c", "Other")),
        document_id="doc",
        backend=Backend(),
    )
    provider = Provider()
    before = state.model_dump_json()
    result = synthesize_descriptions(state, CallJournal(tmp_path, provider))
    assert provider.calls == 1
    assert len(result) == 2
    assert result[0].review_status == "UNREVIEWED"
    assert result[0].source_mention_ids == ("a", "b")
    assert state.model_dump_json() == before

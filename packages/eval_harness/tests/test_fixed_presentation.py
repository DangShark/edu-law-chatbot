import asyncio
import hashlib
import json

import pytest
from edu_law_eval.fixed_presentation import presentation_pairs


def test_fixed_pairs_are_balanced_once_each_and_require_exact_stage_counts():
    cases = [{"caseId": str(index), "stage": "GENERATION" if index < 6 else "CLARIFICATION"}
             for index in range(8)]
    pairs = presentation_pairs(cases)
    assert len(pairs) == len(set((item["caseId"], item["profile"]) for item in pairs)) == 16
    assert sum(item["profile"] == "LEGACY_ORDER" for item in pairs[::2]) == 4
    assert sum(item["profile"] == "SOURCES_FIRST" for item in pairs[::2]) == 4
    assert sum(item["maxCalls"] for item in pairs) == 80
    assert pairs == presentation_pairs(cases)
    with pytest.raises(ValueError):
        presentation_pairs(cases[:-1])
    with pytest.raises(ValueError):
        presentation_pairs([dict(item, stage="GENERATION") for item in cases])


@pytest.mark.parametrize("fatal", [False, True])
def test_preparation_and_execution_bind_sources_and_preserve_all_slots(
    monkeypatch, tmp_path, fatal,
):
    from edu_law_eval.fixed_presentation import (
        prepare_fixed_presentation,
        run_fixed_presentation,
        validate_presentation_freeze,
    )

    def write(name, data):
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(data, encoding="utf8")
        return target

    evidence = [{"nodeId": "synthetic", "documentId": "synthetic", "text": "Literal rule.",
                 "hierarchyPath": ["Clause"], "pageStart": 1, "pageEnd": 1,
                 "retrievalMethods": ["TREE"], "score": 1}]
    pending = {"required": True, "missingSlots": ["PERIOD"], "question": "Which year?"}
    cases_path = write("saved/cases.jsonl", json.dumps({"caseId": "saved", "question": "Question?",
        "audit": {"initial_evidence": evidence}, "clarificationReviews": [{
            "pending": pending, "context": {}, "evidence": evidence}]}) + "\n")
    attempt_path = write("saved/attempts.jsonl", json.dumps({"event": "START", "caseId": "saved",
        "messages": [{"content": "System"}, {"content": json.dumps({"question": "Question?",
            "context": {}, "evidence": evidence, "questionParts": [{"questionId": "Q1",
            "question": "Question?"}], "requiredDocumentIds": [], "repairFeedback": None})}]})
        + "\n")
    recipe = write("recipe.json", json.dumps({
        "sourceCasesSha256": hashlib.sha256(cases_path.read_bytes()).hexdigest(),
        "sourceAttemptsSha256": hashlib.sha256(attempt_path.read_bytes()).hexdigest(),
        "reviewProvenance": "SYNTHETIC", "cases": [dict(caseId=str(i), savedCaseId="saved",
            stage="GENERATION" if i < 6 else "CLARIFICATION", role="fast") for i in range(8)],
    }))
    for name in ("data/processed/clean-tree-v1-1.json",
                 "data/indexes/bookrag-aiteamvn-2048-v1/citation-tree.json",
                 "data/indexes/bookrag-aiteamvn-2048-v1/manifest.json",
                 "docs/specs/t118-sources-first-presentation-v1.md",
                 "docs/decisions/0084-sources-first-presentation-fixed-context.md",
                 "pyproject.toml", "uv.lock"):
        write(name, "Fixture")
    monkeypatch.setattr("edu_law_eval.fixed_presentation.bookrag_sources", lambda _: None)
    freeze = tmp_path / "tmp/nested/new/freeze.json"
    prepare_fixed_presentation(tmp_path, recipe, tmp_path / "saved", freeze)
    manifest = validate_presentation_freeze(tmp_path, freeze)
    assert len(manifest["pairs"]) == 16
    assert all(case["evidence"] == evidence for case in manifest["cases"])
    with pytest.raises(FileExistsError):
        prepare_fixed_presentation(tmp_path, recipe, tmp_path / "saved", freeze)

    from contextlib import ExitStack

    import httpx
    from edu_law_rag.providers.empiriolabs import EmpirioLabsChatClient, EmpirioLabsChatSettings
    from edu_law_rag.providers.query_factory import QueryProviders
    from edu_law_rag.retrieval.sources import CitationMetadata

    class Sources:
        def resolve(self, node):
            return CitationMetadata(node_id=node, document_id="synthetic",
                document_number="Synthetic", document_title="Fixture", hierarchy_path=("Clause",),
                excerpt="Literal rule.", canonical_path="data/main_data/canonical/fixture.pdf",
                canonical_page_start=1, canonical_page_end=1)

    def transport(request):
        if fatal:
            return httpx.Response(401, json={"error": "Private body"})
        schema = json.loads(request.content)["response_format"]["json_schema"]["schema"]
        properties = schema["properties"]
        if "sections" in properties:
            answer = {"sections": [{"questionId": "Q1", "status": "ANSWERED", "claims": [
                {"text": "Literal rule.", "references": [{"evidenceId": "E1",
                "nodeId": "synthetic"}]}], "missingInformation": None}]}
        elif "required" in properties:
            answer = pending | {"answerableConditionally": False, "release": None,
                "requirements": [{"slot": "PERIOD", "evidenceId": "E1", "nodeId": "synthetic",
                "quote": "Literal rule.", "reason": "Need year."}]}
        else:
            answer = {"claims": [{"supported": True}], "complete": True,
                      "applicable": True, "granular": True}
        return httpx.Response(200, json={"model": "qwen3-5-4b", "usage": {"total_tokens": 42},
            "choices": [{"message": {"content": json.dumps(answer)}, "finish_reason": "stop"}]})

    monkeypatch.setattr("edu_law_eval.fixed_presentation.bookrag_sources", lambda _: Sources())
    with httpx.Client(transport=httpx.MockTransport(transport)) as http:
        client = EmpirioLabsChatClient(EmpirioLabsChatSettings.from_mapping({
            "EMPIRIOLABS_API_KEY": "fixture-key"}), http)
        providers = QueryProviders(client, client, client, client, client, client, ExitStack())
        report = asyncio.run(run_fixed_presentation(
            tmp_path, freeze, tmp_path / "tmp/run", providers,
        ))
        assert report["pairs"] == 16
        assert report["technicalStatus"] == ("FAIL" if fatal else "PASS")
        assert report["physicalCalls"] == (1 if fatal else 28)
        assert report["judgeCalls"] == 0
        with pytest.raises(FileExistsError):
            asyncio.run(run_fixed_presentation(tmp_path, freeze, tmp_path / "tmp/other", providers))
    rows = [json.loads(line) for line in
            (tmp_path / "tmp/run/cases.jsonl").read_text(encoding="utf8").splitlines()]
    assert len(rows) == 16
    assert sum(row["status"] == "NOT_RUN" for row in rows) == (15 if fatal else 0)
    assert "fixture-key" not in (tmp_path / "tmp/run/attempts.jsonl").read_text(encoding="utf8")
    cases_path.write_text("changed", encoding="utf8")
    with pytest.raises(ValueError, match="INPUT_DRIFT"):
        validate_presentation_freeze(tmp_path, freeze)

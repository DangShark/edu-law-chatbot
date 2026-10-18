import asyncio
import json

import pytest
from edu_law_eval.requirements_controls import (
    _CODE,
    ControlJournal,
    freeze_requirement_controls,
    run_requirement_controls,
    validate_requirement_controls,
)
from edu_law_rag.providers.chat import ProviderRequestError
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.workflow.contracts import Citation
from edu_law_rag.workflow.grounded import (
    ClaimReference,
    GroundedClaim,
    GroundedDraft,
    GroundedSection,
    GroundedSectionStatus,
)
from test_calibration_freeze import Sources


@pytest.fixture
def frozen(tmp_path):
    pdf = tmp_path / "data/main_data/canonical/source.pdf"
    pdf.parent.mkdir(parents=True)
    pdf.write_bytes(b"canonical")
    for name in _CODE:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("frozen code", encoding="utf8")
    evidence = Evidence(
        node_id="node",
        document_id="doc",
        text="Rule",
        hierarchy_path=("Article",),
        page_start=1,
        page_end=1,
        score=1,
        retrieval_methods=(RetrievalMethod.LEXICAL,),
    )
    draft = GroundedDraft(
        answer="Rule",
        claims=(
            GroundedClaim(
                text="Rule", references=(ClaimReference(evidence_id="E1", node_id="node"),)
            ),
        ),
        citations=(
            Citation(
                evidence_id="E1",
                node_id="node",
                document_id="doc",
                document_number="1/2022",
                hierarchy_path=("Article",),
                canonical_page=1,
            ),
        ),
    )
    draft = draft.model_copy(
        update={
            "sections": (
                GroundedSection(
                    question_id="Q1", status=GroundedSectionStatus.ANSWERED, claims=draft.claims
                ),
            )
        }
    )
    files = []
    for batch in ("original", "fresh"):
        path = tmp_path / f"{batch}.json"
        path.write_text(
            json.dumps(
                {
                    "cases": [
                        {
                            "caseId": f"{batch}-{i}",
                            "question": f"Rule question {i}?",
                            "context": {},
                            "evidence": [evidence.model_dump(mode="json")],
                            "draft": draft.model_dump(mode="json"),
                            "expectedStatus": "PASS" if i < 4 else "FAIL",
                            "questionParts": [{"questionId": "Q1", "question": "Rule?"}],
                            "requiredDocumentIds": [],
                        }
                        for i in range(8)
                    ]
                }
            ),
            encoding="utf8",
        )
        files.append(path)
    out = tmp_path / "tmp/frozen"
    freeze_requirement_controls(
        repository_root=tmp_path,
        original_path=files[0],
        fresh_path=files[1],
        output_dir=out,
        sources=Sources(),
    )
    return tmp_path, out


def test_control_code_drift_refuses_before_network(frozen):
    root, out = frozen
    (root / _CODE[0]).write_text("changed", encoding="utf8")
    with pytest.raises(ValueError, match="drift"):
        validate_requirement_controls(root, out, Sources())


def test_original_control_run_freezes_without_draft_to_planner_and_no_semantic_retries(frozen):
    root, out = frozen
    responses = []
    for i in range(8):
        responses.extend(
            [
                json.dumps(
                    {
                        "items": [
                            {
                                "questionId": "Q1",
                                "target": "RULE",
                                "scope": "Rule",
                                "ruleAnchors": [0],
                                "inputAnchors": [],
                                "dependsOn": [],
                                "missingInputs": [],
                                "missingRules": [],
                            }
                        ]
                    }
                ),
                json.dumps(
                    {
                        "items": [
                            {
                                "requirementId": "R1",
                                "verdict": "SUPPORTED" if i < 4 else "CONTRADICTED",
                                "claimIndices": [0],
                                "application": "Rule applied.",
                                "derivedValues": [],
                            }
                        ],
                        "claims": [i < 4],
                        "applicable": True,
                        "granular": True,
                    }
                ),
            ]
        )
    provider = FakeJsonChatProvider(model="fake", responses=responses)
    result = asyncio.run(
        run_requirement_controls(
            repository_root=root,
            frozen_dir=out,
            output_dir=root / "tmp/live",
            provider=provider,
            sources=Sources(),
            batch="original",
            confirm_live_api=True,
        )
    )
    assert result["gate"] == "PASS" and result["providerCalls"] == 16
    assert all("expectedStatus" not in call[1].content for call in provider.calls)
    assert all("claims" not in json.loads(call[1].content) for call in provider.calls[::2])
    with pytest.raises(FileExistsError):
        asyncio.run(run_requirement_controls(repository_root=root, frozen_dir=out,
            output_dir=root / 'tmp/attempt-reset', provider=provider, sources=Sources(),
            batch='original', confirm_live_api=True))
    assert len(provider.calls) == 16 and not (root / 'tmp/attempt-reset').exists()


def test_fresh_batch_requires_passing_original_receipt_before_inference(frozen):
    root, out = frozen
    provider = FakeJsonChatProvider(model="fake", responses=[])
    with pytest.raises(ValueError, match="PASS"):
        asyncio.run(
            run_requirement_controls(
                repository_root=root,
                frozen_dir=out,
                output_dir=root / "tmp/live",
                provider=provider,
                sources=Sources(),
                batch="fresh",
                confirm_live_api=True,
            )
        )
    assert not provider.calls and not (root / "tmp/live").exists()


def test_control_journal_never_exceeds_forty_attempts(tmp_path):
    journal = ControlJournal(
        FakeJsonChatProvider(model="fake", responses=["{}"] * 40), tmp_path / "attempts.jsonl"
    )

    async def run():
        for _ in range(40):
            await journal.complete_json(())
        with pytest.raises(ProviderRequestError):
            await journal.complete_json(())

    asyncio.run(run())
    assert journal.calls == 40
    assert len(journal.path.read_text(encoding="utf8").splitlines()) == 80

"""Cross-consumer source contract: synthetic inputs, no provider/network access."""

import asyncio
import json
from dataclasses import dataclass

import pytest
from edu_law_rag.providers.chat import ProviderResponseError
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.sources import CitationMetadata
from edu_law_rag.workflow.clarification import ClarificationAgent, ClarificationDecision
from edu_law_rag.workflow.contracts import (
    Citation,
    ContextSlot,
    QuestionContext,
    VerificationStatus,
)
from edu_law_rag.workflow.grounded import (
    ClaimReference,
    GroundedClaim,
    GroundedDraft,
    GroundedGenerator,
)
from edu_law_rag.workflow.verification import CitationVerifier

DOC = "vnu_qd_3626_2022"
TEXT = "Visible anchor."
CLAIM = "A source-grounded explanation."


def metadata(node: str = "root", **updates) -> CitationMetadata:
    return CitationMetadata(
        node_id=node,
        document_id=DOC,
        document_number="SYNTHETIC",
        document_title="Synthetic document",
        hierarchy_path=("Synthetic article",),
        excerpt=TEXT,
        canonical_path="data/main_data/canonical/synthetic.pdf",
        canonical_page_start=7,
        canonical_page_end=7,
    ).model_copy(update=updates)


def evidence(**updates) -> Evidence:
    return Evidence(
        node_id="root", document_id=DOC, text=TEXT,
        hierarchy_path=("Synthetic article",), page_start=7, page_end=7,
        retrieval_methods=(RetrievalMethod.TREE,), score=1,
    ).model_copy(update=updates)


class Sources:
    def __init__(self, source: CitationMetadata, *, absent: bool = False):
        self.source = source
        self.absent = absent

    def resolve(self, node: str) -> CitationMetadata:
        if self.absent:
            raise KeyError(node)
        return self.source


@dataclass(frozen=True)
class SourceCase:
    shown: Evidence
    source: CitationMetadata
    node: str = "root"
    quote: str = TEXT
    absent: bool = False


VALID = {
    "plain": SourceCase(evidence(), metadata()),
    "primary_clipped": SourceCase(
        evidence(), metadata(canonical_page_start=6, canonical_page_end=8),
    ),
    "primary_heading": SourceCase(evidence(page_start=6), metadata()),
    "covered": SourceCase(
        evidence(covered_node_ids=("child",)), metadata("child"), node="child",
    ),
    "interleaved_fragments": SourceCase(
        evidence(text="Intro.\nNested detail.\nTail.", covered_node_ids=("child",)),
        metadata("child", excerpt="Intro.\nTail.", source_fragments=("Intro.", "Tail.")),
        node="child", quote="Intro.",
    ),
}

INVALID = {
    "wrong_document": SourceCase(evidence(), metadata(document_id="other")),
    "uncovered_sibling": SourceCase(evidence(), metadata("sibling"), node="sibling"),
    "unknown_node": SourceCase(evidence(), metadata(), absent=True),
    "resolver_identity_mismatch": SourceCase(evidence(), metadata("other-node")),
    "covered_end_page_outside": SourceCase(
        evidence(covered_node_ids=("child",)),
        metadata("child", canonical_page_end=8), node="child",
    ),
    "primary_disjoint_pages": SourceCase(
        evidence(), metadata(canonical_page_start=8, canonical_page_end=8),
    ),
    "primary_non_nested_overlap": SourceCase(
        evidence(page_start=7, page_end=8),
        metadata(canonical_page_start=6, canonical_page_end=7),
    ),
    "covered_hidden_text": SourceCase(
        evidence(covered_node_ids=("child",)),
        metadata("child", excerpt="Hidden condition."), node="child",
    ),
    "covered_missing_fragment": SourceCase(
        evidence(text="Intro.", covered_node_ids=("child",)),
        metadata("child", excerpt="Intro.\nTail.", source_fragments=("Intro.", "Tail.")),
        node="child", quote="Intro.",
    ),
}


def generator_payload(node: str) -> str:
    return json.dumps({"sections": [{"questionId": "Q1", "status": "ANSWERED", "claims": [
        {"text": CLAIM, "references": [{"evidenceId": "E1", "nodeId": node}]},
    ]}]})


def generate(case: SourceCase):
    provider = FakeJsonChatProvider(
        model="offline", responses=[generator_payload(case.node)] * 2,
    )
    result = asyncio.run(GroundedGenerator(
        provider, Sources(case.source, absent=case.absent),
    ).generate("Explain the provision.", QuestionContext(), (case.shown,)))
    return result, provider


def verify(case: SourceCase):
    citation = Citation(
        evidence_id="E1", node_id=case.node, document_id=case.source.document_id,
        document_number=case.source.document_number,
        hierarchy_path=case.source.hierarchy_path,
        canonical_page=case.source.canonical_page_start,
    )
    claim = GroundedClaim(text=CLAIM, references=(
        ClaimReference(evidence_id="E1", node_id=case.node),
    ))
    draft = GroundedDraft(answer=CLAIM, claims=(claim,), citations=(citation,))
    provider = FakeJsonChatProvider(model="offline", responses=[json.dumps({
        "claims": [{"supported": True}], "complete": True,
        "applicable": True, "granular": True,
    })])
    result = asyncio.run(CitationVerifier(
        provider, Sources(case.source, absent=case.absent),
    ).verify("Explain the provision.", QuestionContext(), (case.shown,), draft))
    return result, provider


def clarify(case: SourceCase, *, required: bool = True):
    ref = {"evidenceId": "E1", "nodeId": case.node, "quote": case.quote}
    payload = {
        "required": required, "missingSlots": ["PROGRAM"] if required else [],
        "question": "Which program?" if required else None,
        "answerableConditionally": False,
        "requirements": [ref | {"slot": "PROGRAM", "reason": "Program is decisive."}]
        if required else [],
        "release": None if required else {
            "kind": "IRRELEVANT_PENDING", "reason": "Pending program is irrelevant.",
            "inputQuote": None, "evidenceRefs": [ref],
        },
    }
    provider = FakeJsonChatProvider(model="offline", responses=[json.dumps(payload)] * 2)
    pending = ClarificationDecision(required=True, missing_slots=(ContextSlot.PROGRAM,),
                                    question="Which program?")
    result = asyncio.run(ClarificationAgent(
        provider, sources=Sources(case.source, absent=case.absent), source_bound_release=True,
    ).resolve("Please assess my case.", QuestionContext(), (case.shown,), pending))
    return result, provider


@pytest.mark.parametrize("case", list(VALID.values()), ids=list(VALID))
def test_generator_accepts_visible_source_and_preserves_canonical_anchor(case):
    draft, provider = generate(case)
    assert draft.citations[0].node_id == case.node
    assert draft.citations[0].canonical_page == case.source.canonical_page_start
    assert len(provider.calls) == 1


@pytest.mark.parametrize("case", list(VALID.values()), ids=list(VALID))
def test_verifier_uses_same_valid_source_contract_as_generator(case):
    result, provider = verify(case)
    assert result.status is VerificationStatus.PASS
    assert result.deterministic_pass is True
    assert len(provider.calls) == 1


@pytest.mark.parametrize("required", [True, False], ids=["requirement", "release"])
@pytest.mark.parametrize("case", list(VALID.values()), ids=list(VALID))
def test_clarification_keeps_valid_literal_witnesses_for_both_outcomes(case, required):
    result, provider = clarify(case, required=required)
    assert result.required is required
    assert result.source_witnesses[0].node_id == case.node
    assert len(provider.calls) == 1


@pytest.mark.parametrize("case", list(INVALID.values()), ids=list(INVALID))
def test_generator_rejects_bad_source_bindings_after_bounded_correction(case):
    with pytest.raises(ProviderResponseError):
        generate(case)


@pytest.mark.parametrize("case", list(INVALID.values()), ids=list(INVALID))
def test_verifier_rejects_bad_sources_before_semantic_model_can_rescue_them(case):
    result, provider = verify(case)
    assert result.status is VerificationStatus.FAIL
    assert result.deterministic_pass is False
    assert result.semantic_pass is None
    assert result.issues
    assert provider.calls == ()


@pytest.mark.parametrize("required", [True, False], ids=["requirement", "release"])
@pytest.mark.parametrize("case", list(INVALID.values()), ids=list(INVALID))
def test_clarification_does_not_let_a_short_quote_bypass_full_source_binding(case, required):
    with pytest.raises(ProviderResponseError):
        clarify(case, required=required)


@pytest.mark.parametrize("name", ["covered_end_page_outside", "covered_hidden_text",
                                  "covered_missing_fragment"])
def test_generator_does_not_advertise_unretrieved_secondary_material(name):
    case = INVALID[name]
    # The primary excerpt is valid; only the secondary target is untrustworthy.
    class PrimaryAndChildSources(Sources):
        def resolve(self, node: str) -> CitationMetadata:
            return metadata(excerpt=case.shown.text) if node == "root" else case.source

    provider = FakeJsonChatProvider(model="offline", responses=[generator_payload("root")])
    asyncio.run(GroundedGenerator(provider, PrimaryAndChildSources(case.source)).generate(
        "Explain the provision.", QuestionContext(), (case.shown,),
    ))
    prompt = json.loads(provider.calls[0][1].content)
    assert prompt["evidence"][0]["text"] == case.shown.text
    assert prompt["evidence"][0]["citableSources"] == []


def test_verifier_primary_clipped_frame_does_not_expand_to_full_canonical_article():
    case = SourceCase(evidence(), metadata(
        excerpt="Hidden precondition.\nVisible anchor.\nHidden exception.",
        canonical_page_start=6, canonical_page_end=8,
    ))
    result, provider = verify(case)
    assert result.status is VerificationStatus.PASS
    payload = json.loads(provider.calls[0][1].content)
    assert payload["citedSources"][0][0]["excerpt"] == TEXT


@pytest.mark.parametrize("required", [True, False])
def test_interleaved_frame_does_not_authorize_a_joined_literal_quote(required):
    case = VALID["interleaved_fragments"]
    case = SourceCase(case.shown, case.source, node=case.node, quote="Intro. Tail.")
    with pytest.raises(ProviderResponseError):
        clarify(case, required=required)


@pytest.mark.parametrize("text", [
    "Fabricated permission.",
    "Visible anchor.\nFabricated permission.",
], ids=["entirely_fabricated", "partly_fabricated"])
def test_generator_rejects_primary_body_without_canonical_provenance(text):
    # Matching node/document/pages do not authorize arbitrary retrieved body text.
    with pytest.raises(ProviderResponseError):
        generate(SourceCase(evidence(text=text), metadata()))


@pytest.mark.parametrize("text", [
    "Fabricated permission.",
    "Visible anchor.\nFabricated permission.",
], ids=["entirely_fabricated", "partly_fabricated"])
def test_verifier_rejects_untraceable_primary_body_before_semantic_pass(text):
    result, provider = verify(SourceCase(evidence(text=text), metadata()))
    assert result.status is VerificationStatus.FAIL
    assert result.deterministic_pass is False
    assert result.semantic_pass is None
    assert result.issues
    assert provider.calls == ()


class NodeSources:
    """Node-aware fixtures distinguish primary, selected member and parent heading."""

    def __init__(self, entries: dict[str, CitationMetadata]):
        self.entries = entries

    def resolve(self, node: str) -> CitationMetadata:
        return self.entries[node]


def run_mapped_source_consumer(consumer, shown, sources):
    if consumer == "generator":
        provider = FakeJsonChatProvider(
            model="offline", responses=[generator_payload(shown.node_id)] * 2,
        )
        draft = asyncio.run(GroundedGenerator(provider, sources).generate(
            "Explain the provision.", QuestionContext(), (shown,),
        ))
        assert draft.citations[0].node_id == shown.node_id
    else:
        source = sources.resolve(shown.node_id)
        claim = GroundedClaim(text=CLAIM, references=(
            ClaimReference(evidence_id="E1", node_id=shown.node_id),
        ))
        citation = Citation(
            evidence_id="E1", node_id=shown.node_id, document_id=source.document_id,
            document_number=source.document_number, hierarchy_path=source.hierarchy_path,
            canonical_page=source.canonical_page_start,
        )
        draft = GroundedDraft(answer=CLAIM, claims=(claim,), citations=(citation,))
        provider = FakeJsonChatProvider(model="offline", responses=[json.dumps({
            "claims": [{"supported": True}], "complete": True,
            "applicable": True, "granular": True,
        })])
        result = asyncio.run(CitationVerifier(provider, sources).verify(
            "Explain the provision.", QuestionContext(), (shown,), draft,
        ))
        assert result.status is VerificationStatus.PASS
        payload = json.loads(provider.calls[0][1].content)
        assert payload["citedSources"][0][0]["excerpt"] == shown.text
    assert len(provider.calls) == 1


@pytest.mark.parametrize("consumer", ["generator", "verifier"])
def test_primary_literal_clip_preserves_only_presented_body(consumer):
    shown = evidence(text="Visible anchor.")
    sources = NodeSources({"root": metadata(
        excerpt="Earlier condition.\nVisible anchor.\nLater exception.",
        canonical_page_start=6, canonical_page_end=8,
    )})
    run_mapped_source_consumer(consumer, shown, sources)


@pytest.mark.parametrize("consumer", ["generator", "verifier"])
@pytest.mark.parametrize("separator", ["\n", " ", "\r\n\t"])
def test_primary_family_body_traces_own_and_selected_covered_fragments(consumer, separator):
    shown = evidence(text="Own rule." + separator + "Selected member rule.",
                     covered_node_ids=("child",))
    sources = NodeSources({
        "root": metadata(excerpt="Own rule.", source_fragments=("Own rule.",)),
        "child": metadata("child", excerpt="Selected member rule.",
                          source_fragments=("Selected member rule.",)),
    })
    run_mapped_source_consumer(consumer, shown, sources)


@pytest.mark.parametrize("consumer", ["generator", "verifier"])
def test_primary_clipped_body_accepts_only_canonical_article_heading_prefix(consumer):
    article = "node:synthetic:2022:article_17"
    node = article + ":clause_2"
    heading = "Điều 17. Canonical title"
    shown = evidence(node_id=node, text=heading + "\nVisible anchor.", page_start=6)
    sources = NodeSources({
        node: metadata(node, excerpt="Earlier condition.\nVisible anchor.\nLater exception."),
        article: metadata(article, excerpt=heading + "\nUnselected article body.",
                          source_fragments=(heading, "Unselected article body."),
                          canonical_page_start=6, canonical_page_end=8),
    })
    run_mapped_source_consumer(consumer, shown, sources)


def test_generator_does_not_treat_fabricated_article_heading_as_provenance():
    node = "node:synthetic:2022:article_17:clause_2"
    case = SourceCase(
        evidence(node_id=node, text="Điều 17. Invented entitlement\nVisible anchor."),
        metadata(node), node=node,
    )
    with pytest.raises(ProviderResponseError):
        generate(case)


def test_verifier_does_not_accept_a_fabricated_article_heading():
    node = "node:synthetic:2022:article_17:clause_2"
    case = SourceCase(
        evidence(node_id=node, text="Điều 17. Invented entitlement\nVisible anchor."),
        metadata(node), node=node,
    )
    result, provider = verify(case)
    assert result.status is VerificationStatus.FAIL
    assert result.deterministic_pass is False
    assert result.semantic_pass is None
    assert provider.calls == ()

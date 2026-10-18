import pytest
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.retrieval.sources import CitationMetadata

DOC = "vnu_qd_3626_2022"
ARTICLE = f"node:{DOC}:attached_regulation:article_17"
CLAUSE = ARTICLE + ":clause_1"
HEADING = "Điều 17. Tên Điều canonical"
BODY = "1. Nội dung khoản đã được truy xuất."
MISSING = "2. Khoản khác không được truy xuất."


class Sources:
    def resolve(self, node_id):
        if node_id not in (ARTICLE, CLAUSE):
            raise KeyError(node_id)
        return CitationMetadata(
            node_id=node_id,
            document_id=DOC,
            document_number="3626/QĐ-ĐHQGHN",
            document_title="Quy chế 2022",
            hierarchy_path=("Điều 17",),
            excerpt=HEADING + " " + BODY + " " + MISSING if node_id == ARTICLE else BODY,
            source_fragments=(HEADING, BODY, MISSING) if node_id == ARTICLE else (BODY,),
            canonical_path="data/main_data/canonical/test.pdf",
            canonical_page_start=4 if node_id == ARTICLE else 5,
            canonical_page_end=5,
        )


def evidence(text=BODY, node_id=CLAUSE, document_id=DOC):
    return Evidence(
        node_id=node_id,
        document_id=document_id,
        text=text,
        hierarchy_path=("Điều 17",),
        page_start=5,
        page_end=5,
        score=0.7,
        retrieval_methods=(RetrievalMethod.DENSE,),
    )


def presenter(budget=36000):
    from edu_law_eval.common_evidence_presentation import CanonicalHeadingPresentation

    return CanonicalHeadingPresentation(Sources(), context_bytes=budget)


def test_adds_only_canonical_heading_not_article_body_or_metadata_credit():
    original = evidence()
    shown = presenter()((original,))[0]
    assert shown.text == HEADING + "\n" + BODY
    assert original.text == BODY and MISSING not in shown.text
    assert shown.node_id == original.node_id and shown.score == original.score
    assert shown.covered_node_ids == original.covered_node_ids == ()
    assert (shown.page_start, shown.page_end) == (4, 5)


@pytest.mark.parametrize("text", [HEADING + "\n" + BODY, HEADING.upper() + "  " + BODY])
def test_existing_heading_is_not_duplicated_and_presentation_is_idempotent(text):
    original = evidence(text)
    policy = presenter()
    assert policy((original,))[0].text == text
    assert policy(policy((original,))) == policy((original,))


def test_header_alone_does_not_prove_unretrieved_body_with_unchanged_scorer():
    from edu_law_eval.retrieval_comparison import visible_context
    from edu_law_eval.retrieval_scoring import (
        EvidenceOption,
        EvidenceRequirementGroup,
        score_retrieval_case,
    )

    item = presenter()((evidence("Một phần nhỏ.", ARTICLE),))[0]
    groups = (EvidenceRequirementGroup(any_of=(EvidenceOption(all_of=(ARTICLE,)),)),)
    assert score_retrieval_case(groups, visible_context((item,), Sources())).recall_at_5 == 0


def test_heading_counts_towards_budget_no_mid_text_cut_or_rank_change():
    size = len((HEADING + "\n" + BODY).encode("utf-8"))
    assert presenter(size - 1)((evidence(),)) == ()
    assert presenter(size)((evidence(),))[0].text == HEADING + "\n" + BODY
    items = (evidence("part1"), evidence("part2"))
    assert [item.text for item in presenter()(items)] == [
        HEADING + "\npart1",
        HEADING + "\npart2",
    ]


def test_wrong_document_fails_closed_and_empty_context_stays_empty():
    assert presenter()(()) == ()
    with pytest.raises(ValueError, match="document"):
        presenter()((evidence(document_id="vnu_qd_3079_2010"),))


def test_no_source_fragment_means_no_guessed_body_or_heading():
    sources = Sources()
    original_resolve = sources.resolve
    sources.resolve = lambda node: original_resolve(node).model_copy(
        update={"source_fragments": ()}
    )
    from edu_law_eval.common_evidence_presentation import CanonicalHeadingPresentation

    assert CanonicalHeadingPresentation(sources)((evidence(),))[0].text == BODY


def test_wrong_article_fragment_fails_instead_of_injecting_foreign_heading():
    sources = Sources()
    original_resolve = sources.resolve
    sources.resolve = lambda node: original_resolve(node).model_copy(
        update={"source_fragments": ("Điều 18. Nguồn khác",)},
    )
    from edu_law_eval.common_evidence_presentation import CanonicalHeadingPresentation

    with pytest.raises(ValueError, match="article"):
        CanonicalHeadingPresentation(sources)((evidence(),))


def test_presented_native_parts_keep_ids_and_cannot_gain_body_from_heading():
    from edu_law_eval.canonical_chunk_bridge import CanonicalChunkBridge
    from edu_law_eval.native_baselines import NativeHit
    from edu_law_eval.retrieval_scoring import (
        EvidenceOption,
        EvidenceRequirementGroup,
        score_retrieval_case,
    )

    metadata = {
        "document_id": DOC,
        "segment": "quy_che",
        "article": "Điều 17",
        "clause": "1",
        "point": None,
        "source": DOC + ".md",
    }
    chunks = [
        {"id": "part" + str(i), "text": text, "metadata": metadata}
        for i, text in enumerate(("1. Nội dung khoản", "đã được truy xuất."))
    ]
    hits = tuple(NativeHit(c["id"], c["text"], metadata["source"], metadata, 1) for c in chunks)
    bridge = CanonicalChunkBridge(chunks=chunks, node_ids=(ARTICLE, CLAUSE), sources=Sources())
    shown = presenter()(bridge.convert(hits, method="B3_GRAPH"))
    units = bridge.metric_units(hits, texts=[item.text for item in shown])
    assert [unit.node_id for unit in units] == ["part0", "part1"]
    groups = (EvidenceRequirementGroup(any_of=(EvidenceOption(all_of=(ARTICLE,)),)),)
    assert score_retrieval_case(groups, units).recall_at_5 == 0
    assert bridge.metric_units(hits)[0].text == chunks[0]["text"]
    with pytest.raises(ValueError, match="presentation"):
        bridge.metric_units(hits, texts=[HEADING + "\n" + BODY + "\n" + MISSING] * 2)

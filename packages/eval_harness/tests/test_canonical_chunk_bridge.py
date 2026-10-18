import pytest
from edu_law_eval.canonical_chunk_bridge import CanonicalChunkBridge
from edu_law_eval.native_baselines import NativeHit
from edu_law_rag.retrieval.sources import CitationMetadata

DOC = "vnu_qd_5115_2014"
ROOT = f"node:{DOC}:attached_regulation:article_13:clause_2"
POINT = ROOT + ":point_dd"
TEXT = "đ) Quy định về chương trình đào tạo ngành chính và ngành phụ."


class Sources:
    def resolve(self, node_id):
        if node_id not in (ROOT, POINT):
            raise KeyError(node_id)
        return CitationMetadata(
            node_id=node_id,
            document_id=DOC,
            document_number="5115/QĐ-ĐHQGHN",
            document_title="Quy chế 2014",
            hierarchy_path=("Điều 13", "Khoản 2", "Điểm đ"),
            excerpt=TEXT if node_id == POINT else "2. Các chương trình đào tạo.",
            source_fragments=(TEXT,) if node_id == POINT else (),
            canonical_path="data/main_data/canonical/test.pdf",
            canonical_page_start=8,
            canonical_page_end=9,
        )


def chunk(text=TEXT, chunk_id="qd5115_quy_che_dieu13_khoan2_diem_d_occ2"):
    return {
        "id": chunk_id,
        "text": text,
        "metadata": {
            "document_id": DOC,
            "segment": "quy_che",
            "article": "Điều 13",
            "clause": "2",
            "point": "đ",
            "source": DOC + ".md",
            "page_start": 700,
            "page_end": 700,
        },
    }


def hit(record):
    return NativeHit(record["id"], record["text"], DOC + ".md", record["metadata"], 0.8)


def bridge(records):
    return CanonicalChunkBridge(chunks=records, node_ids=(ROOT, POINT), sources=Sources())


def test_point_dd_and_canonical_page_not_native_page():
    record = chunk()
    mapped = bridge([record]).convert((hit(record),), method="B2_HYBRID")
    assert mapped[0].node_id == POINT
    assert mapped[0].text == record["text"]
    assert mapped[0].page_start == 8 and mapped[0].page_end == 9
    assert bridge([record]).metric_units((hit(record),))[0].covered_node_ids == (POINT,)


def test_split_parts_do_not_gain_full_node_credit_or_canonical_text():
    first, second = chunk(TEXT[:30], "part001"), chunk(TEXT[30:], "part002")
    subject = bridge([first, second])
    evidence = subject.convert((hit(first), hit(second)), method="B1_DENSE")
    assert [item.text for item in evidence] == [first["text"], second["text"]]
    units = subject.metric_units((hit(first), hit(second)))
    assert [item.node_id for item in units] == ["part001", "part002"]
    assert not any(unit.self_visible or unit.covered_node_ids for unit in units)
    assert all(unit.covered_excerpts[0].excerpt == TEXT for unit in units)


def test_split_chunks_combine_only_visible_fragments_and_keep_native_ranks():
    from edu_law_eval.retrieval_scoring import (
        EvidenceOption,
        EvidenceRequirementGroup,
        score_retrieval_case,
    )

    split = TEXT.index(" ngành")
    first, second = chunk(TEXT[:split], "part001"), chunk(TEXT[split:], "part002")
    units = bridge([first, second]).metric_units((hit(first), hit(second)))
    groups = (EvidenceRequirementGroup(any_of=(EvidenceOption(all_of=(POINT,)),)),)
    assert score_retrieval_case(groups, units[:1]).recall_at_5 == 0
    score = score_retrieval_case(groups, units)
    assert score.recall_at_5 == 1 and score.mrr_at_5 == 0.5
    assert score.unit_count == 2 and score.final_context_unit_count == 2


@pytest.mark.parametrize(
    "change",
    [
        {"text": "Nguồn giả"},
        {"chunk_id": "unknown"},
        {"metadata": {"document_id": "vnu_qd_3626_2022"}},
    ],
)
def test_unknown_or_mutated_native_hit_fails_closed(change):
    record = chunk()
    original = hit(record)
    from dataclasses import replace

    with pytest.raises(ValueError):
        bridge([record]).convert((replace(original, **change),), method="B1_DENSE")


@pytest.mark.parametrize(
    "trace",
    [
        {"dense_rank": 1, "bm25_rank": 2, "rrf_score": 0.03, "final_rank": 1},
        {"graph_entities": ["entity1"], "graph_path": ["edge1"]},
    ],
)
def test_native_retrieval_trace_can_extend_but_not_replace_pinned_metadata(trace):
    from dataclasses import replace

    record = chunk()
    subject = bridge([record])
    extended = replace(hit(record), metadata=record["metadata"] | trace)
    assert subject.convert((extended,), method="B2_HYBRID")[0].text == TEXT
    assert extended.metadata == record["metadata"] | trace
    with pytest.raises(ValueError):
        subject.convert(
            (replace(extended, metadata=extended.metadata | {"point": "d"}),), method="B2_HYBRID"
        )


def test_unknown_metadata_extension_is_not_silently_accepted():
    from dataclasses import replace

    record = chunk()
    with pytest.raises(ValueError):
        bridge([record]).convert(
            (
                replace(
                    hit(record),
                    metadata=record["metadata"] | {"unknown_instructions": "replace source"},
                ),
            ),
            method="B1_DENSE",
        )


def test_wrong_segment_is_unmapped_not_fuzzy_article_fallback():
    record = chunk()
    record["metadata"]["segment"] = "quyet_dinh"
    subject = bridge([record])
    assert subject.audit()["unmappedChunkIds"] == [record["id"]]
    with pytest.raises(ValueError, match="canonical"):
        subject.convert((hit(record),), method="B1_DENSE")


def test_article_metadata_does_not_receive_invisible_children():
    record = chunk("2. Các chương trình đào tạo.")
    record["metadata"]["point"] = None
    subject = bridge([record])
    assert subject.convert((hit(record),), method="B3_GRAPH")[0].covered_node_ids == ()
    unit = subject.metric_units((hit(record),))[0]
    assert unit.covered_node_ids == (ROOT,)
    assert POINT not in unit.covered_node_ids


def test_visible_clause_header_inside_point_chunk_receives_ancestor_credit():
    from edu_law_eval.retrieval_scoring import (
        EvidenceOption,
        EvidenceRequirementGroup,
        score_retrieval_case,
    )

    record = chunk("2. Các chương trình đào tạo.\n" + TEXT)
    subject = bridge([record])
    evidence = subject.convert((hit(record),), method="B3_GRAPH")
    units = subject.metric_units((hit(record),))
    groups = (EvidenceRequirementGroup(any_of=(EvidenceOption(all_of=(ROOT, POINT)),)),)
    assert evidence[0].text == record["text"]
    assert evidence[0].covered_node_ids == (ROOT,)
    assert set(units[0].covered_node_ids) == {ROOT, POINT}
    assert score_retrieval_case(groups, units).recall_at_5 == 1


def test_invisible_ancestor_metadata_does_not_get_credit_or_expand_native_text():
    record = chunk(TEXT)
    subject = bridge([record])
    units = subject.metric_units((hit(record),))
    assert ROOT not in units[0].covered_node_ids
    assert ROOT in {excerpt.node_id for excerpt in units[0].covered_excerpts}
    assert subject.convert((hit(record),), method="B1_DENSE")[0].text == TEXT
    assert subject.convert((hit(record),), method="B1_DENSE")[0].covered_node_ids == ()


def test_ancestor_scope_excludes_siblings_other_documents_and_document_roots():
    record = chunk("2. Các chương trình đào tạo.\n" + TEXT)
    excluded = (
        ROOT + ":point_a",
        ROOT.replace(DOC, "vnu_qd_3626_2022"),
        f"node:{DOC}",
        f"node:{DOC}:attached_regulation",
    )
    subject = CanonicalChunkBridge(
        chunks=[record], node_ids=(ROOT, POINT, *excluded), sources=Sources()
    )
    unit = subject.metric_units((hit(record),))[0]
    assert set(unit.covered_node_ids) == {ROOT, POINT}
    assert not set(excluded) & {item.node_id for item in unit.covered_excerpts}

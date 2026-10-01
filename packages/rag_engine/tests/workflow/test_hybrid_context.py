from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.workflow.hybrid_context import select_hybrid_context


def item(node: str, doc: str, text: str) -> Evidence:
    return Evidence(
        node_id=node,
        document_id=doc,
        text=text,
        hierarchy_path=(node,),
        page_start=1,
        page_end=1,
        score=1,
        retrieval_methods=(RetrievalMethod.DENSE, RetrievalMethod.LEXICAL),
    )


def test_byte_budget_balances_documents_without_truncating_text() -> None:
    evidence = (
        item("a", "2010", "a" * 10),
        item("b", "2010", "b" * 10),
        item("c", "2014", "c" * 10),
        item("d", "2022", "đ" * 5),
    )
    selected = select_hybrid_context(evidence, ("2010", "2014", "2022"), 30)
    assert [x.node_id for x in selected] == ["a", "c", "d"]
    assert sum(len(x.text.encode("utf-8")) for x in selected) == 30


def test_oversized_provision_is_not_cut_and_other_provisions_can_fit() -> None:
    assert select_hybrid_context((item("a", "2010", "a" * 20),), ("2010",), 10) == ()

import pytest
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod
from edu_law_rag.workflow.literal_context import literal_conversion_context


def item(node, doc, text):
    return Evidence(
        node_id=node, document_id=doc, text=text, hierarchy_path=('Điều 1',),
        page_start=1, page_end=1, score=1, retrieval_methods=(RetrievalMethod.DENSE,),
    )


def test_grade_lookup_keeps_complete_tables_and_every_requested_document():
    tables = (
        item('a', 'old', 'Điều kiện và ngoại lệ. A+: ...; B+: ...; B: ...; C: ...'),
        item('b', 'new', 'B+: ...; B: ...; Ngoại lệ giữ nguyên.'),
    )
    noise = item('c', 'old', 'B: ...; quy định khác.')
    assert literal_conversion_context(
        'Điểm B+ tương ứng với điểm số bao nhiêu?', (*tables, noise), ('old', 'new'),
    ) == tables


@pytest.mark.parametrize('question', [
    'Điểm B+ có được học cải thiện và dùng để tốt nghiệp không?',
    'Điểm B+ tương ứng mức nào nếu tôi muốn xếp loại tốt nghiệp?',
    'Điểm B+ và D+ tương ứng điểm số nào?',
    'Những điểm nào được học cải thiện?',
])
def test_scenarios_and_ambiguous_questions_keep_broad_evidence(question):
    evidence = (item('a', 'old', 'B+: ...'), item('b', 'old', 'Điều kiện khác.'))
    assert literal_conversion_context(question, evidence, ('old',)) == evidence


def test_missing_grade_in_one_version_keeps_broad_context_instead_of_hiding_it():
    evidence = (item('a', 'old', 'B+: ...'), item('b', 'new', 'Thang điểm A, B, C.'))
    assert literal_conversion_context(
        'Điểm B+ quy đổi như thế nào?', evidence, ('old', 'new'),
    ) == evidence


def test_typographic_grade_symbol_matches_without_rewriting_source_text():
    evidence = (item('a', 'old', 'D⁺: ...; Điều kiện giữ nguyên.'), item('b', 'old', 'D: ...'))
    selected = literal_conversion_context('Điểm D+ quy đổi như thế nào?', evidence, ('old',))
    assert selected == (evidence[0],)
    assert selected[0].text == 'D⁺: ...; Điều kiện giữ nguyên.'

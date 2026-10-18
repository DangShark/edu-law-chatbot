"""Offline QC tests distinguish source integrity from semantic approval."""
import copy
import importlib
import json
from pathlib import Path

import pytest
from edu_law_rag.retrieval.sources import CitationMetadata

ROOT = Path(__file__).resolve().parents[3]
SCHEMA = json.loads((ROOT / 'data/benchmarks/gold-pilot-candidate-v1.schema.json')
                    .read_text(encoding='utf8'))
CANONICAL = 'data/main_data/canonical/3079_2010_quy_che_dao_tao_dai_hoc_trich_tu_phan_I.pdf'


def api():
    return importlib.import_module('edu_law_eval.benchmark_qc')


def case():
    row = json.loads((ROOT / 'data/benchmarks/gold-300-candidates-v1.json')
                     .read_text(encoding='utf8'))[0]
    row['evidence'][0]['canonicalPdfSha256'] = 'a'*64
    return row


class Sources:
    def resolve(self, node_id):
        if node_id != case()['evidence'][0]['nodeId']:
            raise KeyError(node_id)
        return CitationMetadata(
            node_id=node_id, document_id='vnu_qd_3079_2010', document_number='3079',
            document_title='Quy chế', hierarchy_path=('Điều 42',),
            excerpt=case()['evidence'][0]['quote'], canonical_path=CANONICAL,
            canonical_page_start=41, canonical_page_end=42,
        )


def audit(rows, **kwargs):
    return api().audit_candidate_cases(
        rows, schema=SCHEMA, sources=Sources(), canonical_hashes={CANONICAL:'a'*64}, **kwargs)


def codes(report):
    return {issue.code for issue in report.issues}


def test_integrity_pass_is_not_semantic_approval():
    report = audit([case()])
    assert report.schema_valid_count == 1 and report.evidence_valid_count == 1
    assert report.blocker_count == 0
    assert report.ready_for_final is False and report.human_reviewed is False
    assert report.semantic_status == 'NOT_REVIEWED'


@pytest.mark.parametrize('mutation,code', [
    ('node','UNKNOWN_NODE'), ('doc','DOCUMENT_MISMATCH'), ('path','PATH_MISMATCH'),
    ('hash','PDF_HASH_MISMATCH'), ('page','PAGE_OUT_OF_RANGE'), ('quote','QUOTE_MISMATCH'),
    ('dangling','DANGLING_SUPPORT_REFERENCE'), ('duplicate-ev','DUPLICATE_EVIDENCE_ID'),
    ('duplicate-claim','DUPLICATE_CLAIM_ID'), ('schema','SCHEMA_INVALID'),
])
def test_each_integrity_defect_has_a_case_local_reason(mutation, code):
    row = case()
    if mutation == 'node':
        row['evidence'][0]['nodeId'] += ':missing'
    elif mutation == 'doc':
        row['evidence'][0]['documentId'] = 'vnu_qd_5115_2014'
    elif mutation == 'path':
        row['evidence'][0]['canonicalPdfPath'] = SCHEMA['properties']['evidence']['items'][
            'properties']['canonicalPdfPath']['enum'][1]
    elif mutation == 'hash':
        row['evidence'][0]['canonicalPdfSha256'] = 'b'*64
    elif mutation == 'page':
        row['evidence'][0]['canonicalPdfPage'] = 43
    elif mutation == 'quote':
        row['evidence'][0]['quote'] = 'điểm thi tối đa 60%'
    elif mutation == 'dangling':
        row['requiredClaims'][0]['supportOptions'][0]['allOfEvidenceIds'] = ['ev-999']
    elif mutation == 'duplicate-ev':
        row['evidence'].append(copy.deepcopy(row['evidence'][0]))
    elif mutation == 'duplicate-claim':
        row['requiredClaims'].append(copy.deepcopy(row['requiredClaims'][0]))
    else:
        row['caseType'] = 'UNKNOWN'
    report = audit([row])
    assert code in codes(report)
    assert report.blocker_count >= 1 and report.total_count == 1
    assert all(issue.case_id == row['caseId'] for issue in report.issues)


def test_duplicate_questions_and_families_are_review_candidates_not_new_independent_units():
    row = case()
    other = copy.deepcopy(row)
    other.update(caseId='pilot-002', question='  '+row['question'].upper()+'! ')
    report = audit([row,other], prior_cases=[{
        'caseId':'dev-001', 'question':row['question'], 'questionFamilyId':row['questionFamilyId']
    }])
    assert report.unique_family_count == 1
    assert {'EXACT_QUESTION_DUPLICATE','SHARED_FAMILY','PRIOR_QUESTION_OVERLAP',
            'PRIOR_FAMILY_OVERLAP'} <= codes(report)
    assert report.blocker_count == 0
    assert report.held_out is False


def test_duplicate_case_ids_are_blockers_not_silently_dropped():
    report = audit([case(),case()])
    assert report.total_count == 2 and 'DUPLICATE_CASE_ID' in codes(report)


def test_insufficient_evidence_search_plan_is_not_an_error_or_absence_proof():
    row = case()
    row.update(caseType='INSUFFICIENT_EVIDENCE', evidence=[],
               sourceSearchPlan=['Rà các chương thi của cả ba PDF.'])
    row['coverage'].update(sourceScope='NONE',sourceForms=[])
    row['requiredClaims'][0]['supportOptions'] = []
    report = audit([row])
    assert report.schema_valid_count == 1 and report.blocker_count == 0
    assert 'NEGATIVE_SEARCH_REVIEW_REQUIRED' in codes(report)


def test_schema_with_network_reference_is_rejected_without_fetch(monkeypatch):
    with pytest.raises(ValueError, match='reference|ref'):
        api().audit_candidate_cases([case()], schema={'$ref':'https://example.com/schema'},
                                    sources=Sources(), canonical_hashes={CANONICAL:'a'*64})


def test_whitespace_only_quote_cannot_pass_substring_check():
    row = case()
    row['evidence'][0]['quote'] = ' \n '
    report = audit([row])
    assert 'QUOTE_MISMATCH' in codes(report) and report.evidence_valid_count == 0


def test_whitespace_normalization_is_disclosed_without_changing_numbers():
    row = case()
    row['evidence'][0]['quote'] = row['evidence'][0]['quote'].replace(' ', '\n')
    report = audit([row])
    assert report.evidence_valid_count == 1
    assert report.quote_match_modes == {'WHITESPACE_NORMALIZED':1}
    assert 'QUOTE_WHITESPACE_NORMALIZED' in codes(report)


def test_all_support_options_are_checked_without_collapsing_or_to_and():
    row = case()
    row['requiredClaims'][0]['supportOptions'].append({'allOfEvidenceIds':['ev-999']})
    report = audit([row])
    assert 'DANGLING_SUPPORT_REFERENCE' in codes(report)


def test_near_questions_are_review_proxies_not_semantic_duplicate_labels():
    first = case()
    second = copy.deepcopy(first)
    second['caseId'] = 'pilot-999'
    second['questionFamilyId'] = 'family-other'
    second['question'] += ' nhé'
    report = audit([first, second])
    assert 'NEAR_QUESTION_REVIEW' in codes(report)
    assert 'EXACT_QUESTION_DUPLICATE' not in codes(report)
    assert report.blocker_count == 0 and report.semantic_status == 'NOT_REVIEWED'


def test_clarification_schema_pass_still_requires_missing_fact_review():
    rows = json.loads((ROOT / 'data/benchmarks/gold-300-candidates-v1.json')
                      .read_text(encoding='utf8'))
    row = next(row for row in rows if row['caseType'] == 'CLARIFICATION')
    report = audit([row])
    assert report.schema_valid_count == 1 and report.blocker_count == 0
    assert 'MISSING_FACTS_REVIEW_REQUIRED' in codes(report)
    assert report.evidence_total_count == 0 and report.ready_for_final is False

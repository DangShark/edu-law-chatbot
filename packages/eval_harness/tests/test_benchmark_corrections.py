"""Benchmark v2.1: audited case corrections on top of the locked v2 (0 LLM)."""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from typing import Any

import pytest
from edu_law_eval.benchmark_corrections import (
    CORRECTIONS_SCHEMA,
    apply_case_correction,
    apply_corrections,
    same_cases_split,
)

ROOT = Path(__file__).resolve().parents[3]
DOC = 'vnu_qd_3626_2022'


def _node(node_id: str, text: str, fragments: list[tuple[int, str]]) -> dict[str, Any]:
    return {'nodeId': node_id, 'documentId': DOC, 'normalizedText': text,
            'hierarchyPath': ['3626/QĐ-ĐHQGHN', 'Quy chế đính kèm', 'Điều 1', node_id],
            'provenance': {'canonicalPath': 'scan.pdf', 'canonicalSha256': '0' * 64},
            'sourceFragments': [{'canonicalPage': page, 'text': part} for page, part in fragments]}


NODES = {
    'n1': _node('n1', '1. Quy tắc một áp dụng.', [(5, '1. Quy tắc một áp dụng.')]),
    'n2': _node('n2', '2. Ngoại lệ ở trang sau.', [(6, '2. Ngoại lệ ở trang sau.')]),
}


def _row() -> dict[str, Any]:
    return {
        'schemaVersion': 'answer-gold-candidate-v2', 'candidateStatus': 'CANDIDATE_UNREVIEWED',
        'caseId': 'bench-001', 'sourceCaseId': 'new-001', 'question': 'Hỏi?',
        'userContext': {'providedFacts': []}, 'caseType': 'DIRECT',
        'applicability': {'scopeNote': 'cũ'}, 'referenceAnswer': 'Đáp án cũ.',
        'requiredClaims': [{'claimId': 'claim-1', 'text': 'Ý cũ.',
                            'supportOptions': [{'allOfEvidenceIds': ['ev-1']}]}],
        'prohibitedClaims': [],
        'evidence': [{'evidenceId': 'ev-1', 'documentId': DOC, 'canonicalPdfPath': 'scan.pdf',
                      'canonicalPdfSha256': '0' * 64, 'canonicalPdfPage': 5, 'nodeId': 'n1',
                      'legalLocation': 'x', 'quote': 'Quy tắc một'}],
        'reasoning': {'type': 'L1_LOOKUP', 'expectedRoute': 'HYBRID_RAG', 'traits': [],
                      'hops': 0, 'documents': [DOC], 'path': []},
    }


def test_a_correction_edits_claims_adds_evidence_and_rederives_reasoning() -> None:
    fixed = apply_case_correction(_row(), {
        'caseId': 'bench-001', 'reason': 'thêm ngoại lệ',
        'referenceAnswer': 'Đáp án mới.', 'evidenceQuotes': {'ev-1': '1. Quy tắc một áp dụng.'},
        'addEvidence': [{'evidenceId': 'ev-2', 'nodeId': 'n2', 'quote': 'Ngoại lệ'}],
        'claims': {'claim-1': {'text': 'Ý mới.'}},
        'addClaims': [{'claimId': 'claim-2', 'text': 'Ngoại lệ.',
                       'supportOptions': [{'allOfEvidenceIds': ['ev-2']}]}],
        'reasoning': {'type': 'R2_REFERENCE_EXCEPTION',
                      'path': [{'from': 'ev-2', 'relation': 'EXCEPTION_TO', 'to': 'ev-1'}]},
    }, NODES)
    assert fixed['referenceAnswer'] == 'Đáp án mới.'
    assert [c['text'] for c in fixed['requiredClaims']] == ['Ý mới.', 'Ngoại lệ.']
    assert fixed['evidence'][0]['quote'] == '1. Quy tắc một áp dụng.'
    added = fixed['evidence'][1]
    assert (added['canonicalPdfPage'], added['quote'], added['legalLocation']) == (
        6, 'Ngoại lệ', '3626/QĐ-ĐHQGHN > Quy chế đính kèm > Điều 1 > n2')
    assert fixed['reasoning']['expectedRoute'] == 'HIERARCHICAL_RAG'
    assert fixed['reasoning']['hops'] == 1


@pytest.mark.parametrize(('change', 'message'), [
    ({'reason': ''}, 'needs a reason'),
    ({'addEvidence': [{'evidenceId': 'ev-2', 'nodeId': 'n2', 'quote': 'không có'}]},
     'quote not in'),
    ({'claims': {'claim-1': {'supportOptions': [{'allOfEvidenceIds': ['ev-9']}]}}},
     'unknown evidence'),
    ({'reasoning': {'type': 'R2_REFERENCE_EXCEPTION'}}, 'R2'),
])
def test_a_correction_that_breaks_quotes_references_or_taxonomy_is_refused(
        change: dict[str, Any], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        apply_case_correction(_row(), {'caseId': 'bench-001', 'reason': 'x', **change}, NODES)


def test_corrections_keep_order_ids_and_report_reroutes() -> None:
    other = {**_row(), 'caseId': 'bench-002'}
    payload = {'schemaVersion': CORRECTIONS_SCHEMA, 'rejected': [{'caseId': 'bench-002'}],
               'corrections': [{'caseId': 'bench-001', 'reason': 'đổi ý',
                                'claims': {'claim-1': {'text': 'Ý mới.'}}}]}
    rows, report = apply_corrections([_row(), other], payload, NODES)
    assert [r['caseId'] for r in rows] == ['bench-001', 'bench-002'] and rows[1] == other
    assert report['corrected'] == ['bench-001'] and report['rerouted'] == []
    assert report['notApplied'] == ['bench-002']
    with pytest.raises(ValueError, match='duplicate or unknown'):
        apply_corrections([_row()], {**payload, 'corrections': payload['corrections'] * 2}, NODES)


def test_the_split_keeps_locked_membership_and_recounts_types() -> None:
    rows = [_row(), {**copy.deepcopy(_row()), 'caseId': 'bench-002'}]
    rows[1]['reasoning']['type'] = 'L2_LIGHT_REASONING'
    split = same_cases_split({'schemaVersion': 'benchmark-v2-split-v1', 'seed': 1,
                              'devFraction': 0.5, 'devCaseIds': ['bench-001'],
                              'heldOutCaseIds': ['bench-002'], 'sourcePath': 'v2.json'},
                             rows, 'v2.1.json', 'abc')
    assert split['devCaseIds'] == ['bench-001'] and split['heldOutCaseIds'] == ['bench-002']
    assert split['heldOutCounts'] == {'L2_LIGHT_REASONING': 1}
    assert split['membershipFrom'] == 'v2.json' and split['sourceSha256'] == 'abc'
    with pytest.raises(ValueError, match='cover exactly'):
        same_cases_split({**split, 'heldOutCaseIds': []}, rows, 'v2.1.json', 'abc')


def test_repository_corrections_reproduce_the_committed_v2_1_dataset() -> None:
    base = json.loads((ROOT / 'data/benchmarks/edu-law-benchmark-v2.json').read_text('utf-8'))
    tree = json.loads((ROOT / 'data/processed/clean-tree-v1-2.json').read_text('utf-8'))
    nodes = {n['nodeId']: n for d in tree['documents'] for n in d['nodes']}
    payload = json.loads(
        (ROOT / 'data/benchmarks/v2-authoring/corrections-v2.1.json').read_text('utf-8'))
    rows, _ = apply_corrections(base, payload, nodes)
    text = json.dumps(rows, ensure_ascii=False, indent=2) + '\n'
    manifest = json.loads(
        (ROOT / 'data/benchmarks/edu-law-benchmark-v2.1.manifest.json').read_text('utf-8'))
    assert hashlib.sha256(text.encode('utf-8')).hexdigest() == manifest['datasetSha256']


def test_repository_corrections_reproduce_the_v2_3_wording_revision_of_v2_2() -> None:
    base = json.loads((ROOT / 'data/benchmarks/edu-law-benchmark-v2.2.json').read_text('utf-8'))
    tree = json.loads((ROOT / 'data/processed/clean-tree-v1-2.json').read_text('utf-8'))
    nodes = {n['nodeId']: n for d in tree['documents'] for n in d['nodes']}
    payload = json.loads(
        (ROOT / 'data/benchmarks/v2-authoring/corrections-v2.3.json').read_text('utf-8'))
    rows, report = apply_corrections(base, payload, nodes)
    text = json.dumps(rows, ensure_ascii=False, indent=2) + '\n'
    manifest = json.loads(
        (ROOT / 'data/benchmarks/edu-law-benchmark-v2.3.manifest.json').read_text('utf-8'))
    assert hashlib.sha256(text.encode('utf-8')).hexdigest() == manifest['datasetSha256']
    # A wording revision: no case changes its label, route or evidence.
    assert report['retyped'] == {} and report['rerouted'] == []
    assert len(report['corrected']) == 54
    assert all(new['evidence'] == old['evidence'] for new, old in zip(rows, base, strict=True))

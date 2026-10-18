"""Deterministic candidate integrity QC; never certify legal meaning or gold status."""
from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from typing import Any, Literal

from jsonschema import Draft202012Validator

from edu_law_eval.answer_judge import SourceLookup
from edu_law_eval.contracts import EvaluationModel
from edu_law_eval.leakage import _token_similarity, normalize_question


class QCIssue(EvaluationModel):
    case_id: str
    index: int
    code: str
    severity: Literal['BLOCKER', 'REVIEW']
    path: str
    message: str
    related_case_ids: tuple[str, ...] = ()


class CandidateQCReport(EvaluationModel):
    total_count: int
    schema_valid_count: int
    evidence_total_count: int
    evidence_valid_count: int
    unique_family_count: int
    blocker_count: int
    issues: tuple[QCIssue, ...]
    coverage: dict[str, dict[str, int]]
    quote_match_modes: dict[str, int]
    semantic_status: Literal['NOT_REVIEWED'] = 'NOT_REVIEWED'
    ready_for_final: Literal[False] = False
    human_reviewed: Literal[False] = False
    held_out: Literal[False] = False


def _reject_refs(value: Any) -> None:
    if isinstance(value, dict):
        if '$ref' in value or '$dynamicRef' in value:
            raise ValueError('QC schema references are not allowed; no remote resolution')
        for item in value.values():
            _reject_refs(item)
    elif isinstance(value, list):
        for item in value:
            _reject_refs(item)


def audit_candidate_cases(
    cases: Sequence[dict[str, Any]], *, schema: dict[str, Any], sources: SourceLookup,
    canonical_hashes: Mapping[str, str], prior_cases: Sequence[Mapping[str, Any]] = (),
) -> CandidateQCReport:
    """Audit all rows, preserving invalid rows in denominators and listing review proxies.

    `sources` is a trusted canonical lookup, not a retriever. `canonical_hashes`
    must come from the caller's locked PDF inventory. No file/network/model access.
    Schema validation precedes shape-dependent checks. No semantic judgments.
    """
    _reject_refs(schema)
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)
    issues: list[QCIssue] = []
    valid: list[tuple[int, dict[str, Any]]] = []
    evidence_total = evidence_valid = 0
    modes: Counter[str] = Counter()
    coverage: dict[str, Counter[str]] = defaultdict(Counter)

    def issue(index: int, row: Mapping[str, Any], code: str, path: str, message: str,
              severity: Literal['BLOCKER', 'REVIEW'] = 'BLOCKER',
              related: tuple[str, ...] = ()) -> None:
        issues.append(QCIssue(case_id=str(row.get('caseId', f'row-{index}')), index=index,
                              code=code, severity=severity, path=path, message=message,
                              related_case_ids=related))

    for index, row in enumerate(cases):
        if isinstance(row.get('evidence'), list):
            evidence_total += len(row['evidence'])
        errors = sorted(validator.iter_errors(row), key=lambda e: str(list(e.absolute_path)))
        if errors:
            for error in errors:
                issue(index, row, 'SCHEMA_INVALID', '/'.join(map(str, error.absolute_path)),
                      f'Schema rule failed: {error.validator}')
            continue
        valid.append((index, row))
        for key, value in (('caseTypes', row['caseType']),
                           ('topics', row['coverage']['topic']),
                           ('questionStyles', row['coverage']['questionStyle']),
                           ('sourceScopes', row['coverage']['sourceScope'])):
            coverage[key][value] += 1
        for form in row['coverage']['sourceForms']:
            coverage['sourceForms'][form] += 1
        for year in row['applicability']['requestedRegulationYears']:
            coverage['requestedYears'][str(year)] += 1
        evidence_ids = [e['evidenceId'] for e in row['evidence']]
        if len(evidence_ids) != len(set(evidence_ids)):
            issue(index, row, 'DUPLICATE_EVIDENCE_ID', 'evidence', 'Evidence IDs must be unique')
        claim_ids = [c['claimId'] for c in row['requiredClaims']]
        if len(claim_ids) != len(set(claim_ids)):
            issue(index, row, 'DUPLICATE_CLAIM_ID', 'requiredClaims', 'Claim IDs must be unique')
        for claim_index, claim in enumerate(row['requiredClaims']):
            for option_index, option in enumerate(claim['supportOptions']):
                if set(option['allOfEvidenceIds']) - set(evidence_ids):
                    issue(index, row, 'DANGLING_SUPPORT_REFERENCE',
                          f'requiredClaims/{claim_index}/supportOptions/{option_index}',
                          'An AND-group references absent evidence; OR alternatives stay separate')
        for ev_index, evidence in enumerate(row['evidence']):
            path = f'evidence/{ev_index}'
            before = len(issues)
            try:
                metadata = sources.resolve(evidence['nodeId'])
            except KeyError:
                issue(index, row, 'UNKNOWN_NODE', path, 'Node absent from canonical lookup')
                continue
            for matches, code, message in (
                (metadata.document_id == evidence['documentId'], 'DOCUMENT_MISMATCH',
                 'Evidence document differs from its node'),
                (metadata.canonical_path == evidence['canonicalPdfPath'], 'PATH_MISMATCH',
                 'Evidence path differs from canonical node'),
                (canonical_hashes.get(metadata.canonical_path) == evidence['canonicalPdfSha256'],
                 'PDF_HASH_MISMATCH', 'Evidence PDF hash differs from locked file'),
                (metadata.canonical_page_start <= evidence['canonicalPdfPage'] <=
                 metadata.canonical_page_end, 'PAGE_OUT_OF_RANGE',
                 'Evidence page outside canonical node span'),
            ):
                if not matches:
                    issue(index, row, code, path, message)
            quote = evidence['quote']
            if not quote.strip():
                issue(index, row, 'QUOTE_MISMATCH', path, 'Quote is whitespace-only')
            elif quote in metadata.excerpt:
                modes['LITERAL'] += 1
            elif ' '.join(quote.split()) in ' '.join(metadata.excerpt.split()):
                modes['WHITESPACE_NORMALIZED'] += 1
                issue(index, row, 'QUOTE_WHITESPACE_NORMALIZED', path,
                      'Only whitespace normalized; PDF/text fidelity needs review', 'REVIEW')
            else:
                issue(index, row, 'QUOTE_MISMATCH', path, 'Quote absent from canonical node text')
            evidence_valid += not any(i.severity == 'BLOCKER' for i in issues[before:])
        documents = {e['documentId'] for e in row['evidence']}
        coverage['evidenceDocumentCombinations']['+'.join(sorted(documents)) or 'NONE'] += 1
        actual_scope = ('NONE' if not documents else 'MULTI_DOCUMENT' if len(documents) > 1
                        else 'SINGLE_PASSAGE' if len(row['evidence']) == 1
                        else 'MULTI_PASSAGE_ONE_DOCUMENT')
        if row['coverage']['sourceScope'] != actual_scope:
            issue(index, row, 'SOURCE_SCOPE_REVIEW', 'coverage/sourceScope',
                  f'Declared scope differs from evidence inventory ({actual_scope})', 'REVIEW')
        if row['caseType'] == 'INSUFFICIENT_EVIDENCE':
            issue(index, row, 'NEGATIVE_SEARCH_REVIEW_REQUIRED', 'sourceSearchPlan',
                  'Search plan is not a completed corpus-bound negative search record', 'REVIEW')
        elif row['caseType'] == 'CLARIFICATION':
            issue(index, row, 'MISSING_FACTS_REVIEW_REQUIRED', 'missingInformation',
                  'Confirm missing facts change the answer; cannot infer this from field presence',
                  'REVIEW')

    grouped: dict[str, list[tuple[int, dict[str, Any]]]] = defaultdict(list)
    groups: tuple[tuple[str, str, Literal['BLOCKER', 'REVIEW']], ...] = (
        ('caseId', 'DUPLICATE_CASE_ID', 'BLOCKER'),
        ('questionFamilyId', 'SHARED_FAMILY', 'REVIEW'),
        ('question', 'EXACT_QUESTION_DUPLICATE', 'REVIEW'))
    for key, code, severity in groups:
        grouped.clear()
        for index, row in valid:
            value = normalize_question(row[key]) if key == 'question' else row[key]
            grouped[value].append((index, row))
        for group in grouped.values():
            if len(group) > 1:
                ids = tuple(r['caseId'] for _, r in group)
                for index, row in group:
                    issue(index, row, code, key, 'Review group; do not count as independent units',
                          severity, ids)
    for offset, (index, row) in enumerate(valid):
        normalized = normalize_question(row['question'])
        for _, other in valid[offset+1:]:
            other_question = normalize_question(other['question'])
            if (normalized != other_question
                    and _token_similarity(normalized, other_question) >= .85):
                issue(index, row, 'NEAR_QUESTION_REVIEW', 'question',
                      'Token Jaccard >=0.85 is a review proxy, not semantic duplication', 'REVIEW',
                      (other['caseId'],))
        for prior in prior_cases:
            related = (str(prior['caseId']),)
            if normalized == normalize_question(str(prior['question'])):
                issue(index, row, 'PRIOR_QUESTION_OVERLAP', 'question',
                      'Normalized question occurs in prior dataset', 'REVIEW', related)
            if row['questionFamilyId'] == prior.get('questionFamilyId'):
                issue(index, row, 'PRIOR_FAMILY_OVERLAP', 'questionFamilyId',
                      'Family occurs in prior dataset; history/review required', 'REVIEW', related)
    return CandidateQCReport(
        total_count=len(cases), schema_valid_count=len(valid),
        evidence_total_count=evidence_total, evidence_valid_count=evidence_valid,
        unique_family_count=len({r['questionFamilyId'] for _, r in valid}),
        blocker_count=sum(i.severity == 'BLOCKER' for i in issues), issues=tuple(issues),
        coverage={k:dict(sorted(v.items())) for k,v in sorted(coverage.items())},
        quote_match_modes=dict(sorted(modes.items())),
    )

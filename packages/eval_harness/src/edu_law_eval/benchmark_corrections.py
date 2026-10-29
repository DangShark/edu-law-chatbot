"""Benchmark v2.1: case-level corrections of the locked v2 dataset after a source audit.

The v2 dataset, its split and lock stay byte-for-byte. A corrections file names each case by
its locked ``caseId`` and states what changes and why (one entry per corrected case); findings
of the audit that were checked and not applied are kept in the same file with their reason.
Case IDs and the dev/held-out membership never change, so v2 and v2.1 scores stay comparable
case by case. Every quote must still be a verbatim span of the Tree (pages are recomputed from
the Tree fragments) and every row must satisfy the v2 taxonomy contract. No model is called.
"""
from __future__ import annotations

import copy
import hashlib
import json
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from edu_law_eval.benchmark_v2 import (
    EXPECTED_ROUTES,
    SPLIT_SCHEMA,
    locate_quote_pages,
    normalize_evidence_pages,
    reasoning_issues,
)

CORRECTIONS_SCHEMA = 'benchmark-v2-corrections-v1'
MANIFEST_SCHEMA = 'benchmark-v2-corrected-manifest-v1'
_EDITABLE = ('question', 'referenceAnswer', 'prohibitedClaims')


def _new_evidence(item: Mapping[str, Any], nodes: Mapping[str, Mapping[str, Any]]
                  ) -> dict[str, Any]:
    """An evidence record for a Tree node, in the v2 field order; the page is set later."""
    node = nodes.get(str(item['nodeId']))
    if node is None:
        raise ValueError(f"unknown evidence node {item['nodeId']}")
    provenance = node['provenance']
    pieces = locate_quote_pages(node, str(item['quote']))
    if pieces is None:
        raise ValueError(f"{item['evidenceId']}: quote not in {item['nodeId']}")
    return {
        'evidenceId': str(item['evidenceId']), 'documentId': node['documentId'],
        'canonicalPdfPath': provenance['canonicalPath'],
        'canonicalPdfSha256': provenance['canonicalSha256'],
        'canonicalPdfPage': pieces[0][0], 'nodeId': node['nodeId'],
        'legalLocation': ' > '.join(node['hierarchyPath']),
        'quote': ''.join(text for _, text in pieces),
    }


def apply_case_correction(row: Mapping[str, Any], correction: Mapping[str, Any],
                          nodes: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """One corrected row; raises when the result breaks quotes, references or the taxonomy."""
    if not correction.get('reason'):
        raise ValueError(f"{correction['caseId']}: a correction needs a reason")
    fixed = copy.deepcopy(dict(row))
    for key in _EDITABLE:
        if key in correction:
            fixed[key] = copy.deepcopy(correction[key])
    if 'providedFacts' in correction:
        fixed['userContext'] = {**fixed['userContext'],
                                'providedFacts': list(correction['providedFacts'])}
    if 'scopeNote' in correction:
        fixed['applicability'] = {**fixed['applicability'], 'scopeNote': correction['scopeNote']}
    evidence = {str(item['evidenceId']): item for item in fixed['evidence']}
    for evidence_id, quote in correction.get('evidenceQuotes', {}).items():
        if evidence_id not in evidence:
            raise ValueError(f"{correction['caseId']}: no evidence {evidence_id}")
        evidence[evidence_id] = _new_evidence(
            {**evidence[evidence_id], 'quote': quote}, nodes)
    for item in correction.get('addEvidence', []):
        if str(item['evidenceId']) in evidence:
            raise ValueError(f"{correction['caseId']}: evidence {item['evidenceId']} exists")
        evidence[str(item['evidenceId'])] = _new_evidence(item, nodes)
    fixed['evidence'] = list(evidence.values())
    claims = {str(claim['claimId']): claim for claim in fixed['requiredClaims']}
    for claim_id, change in correction.get('claims', {}).items():
        if claim_id not in claims:
            raise ValueError(f"{correction['caseId']}: no claim {claim_id}")
        claims[claim_id] = {**claims[claim_id], **copy.deepcopy(dict(change))}
    for claim in correction.get('addClaims', []):
        if str(claim['claimId']) in claims:
            raise ValueError(f"{correction['caseId']}: claim {claim['claimId']} exists")
        claims[str(claim['claimId'])] = copy.deepcopy(dict(claim))
    fixed['requiredClaims'] = list(claims.values())
    reasoning = {**fixed['reasoning'], **copy.deepcopy(dict(correction.get('reasoning', {})))}
    kind = str(reasoning['type'])
    reasoning.update(expectedRoute=EXPECTED_ROUTES.get(kind), hops=len(reasoning['path']),
                     documents=sorted({str(item['documentId']) for item in fixed['evidence']}))
    fixed['reasoning'] = {key: reasoning[key] for key in (
        'type', 'expectedRoute', 'traits', 'hops', 'documents', 'path', 'note')
        if key in reasoning and (key != 'note' or reasoning[key])}
    known = set(evidence)
    used = {i for claim in fixed['requiredClaims'] for option in claim['supportOptions']
            for i in option['allOfEvidenceIds']}
    used |= {str(step[end]) for step in reasoning['path'] for end in ('from', 'to')}
    if missing := sorted(used - known):
        raise ValueError(f"{correction['caseId']}: references unknown evidence {missing}")
    normalize_evidence_pages(fixed, nodes)
    if problems := reasoning_issues(fixed):
        raise ValueError(f"{correction['caseId']}: {problems}")
    return fixed


def apply_corrections(rows: Sequence[Mapping[str, Any]], payload: Mapping[str, Any],
                      nodes: Mapping[str, Mapping[str, Any]]
                      ) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """The corrected dataset (same order and IDs) and a per-case change report."""
    if payload.get('schemaVersion') != CORRECTIONS_SCHEMA:
        raise ValueError('unsupported corrections file')
    by_id = {str(row['caseId']): row for row in rows}
    corrections = list(payload['corrections'])
    ids = [str(item['caseId']) for item in corrections]
    if len(set(ids)) != len(ids) or set(ids) - set(by_id):
        raise ValueError(f"duplicate or unknown corrected cases {sorted(set(ids) - set(by_id))}")
    fixed = {str(item['caseId']): apply_case_correction(by_id[str(item['caseId'])], item, nodes)
             for item in corrections}
    out = [fixed.get(str(row['caseId']), copy.deepcopy(dict(row))) for row in rows]
    # Every quote, corrected or not, must still be a span of the Tree the dataset is built on.
    stale = [f"{row['caseId']} {item['evidenceId']}" for row in out for item in row['evidence']
             if locate_quote_pages(nodes[str(item['nodeId'])], str(item['quote'])) is None]
    if stale:
        raise ValueError(f'quotes not in the Tree: {stale[:5]}')
    retyped = {cid: [by_id[cid]['reasoning']['type'], row['reasoning']['type']]
               for cid, row in fixed.items()
               if row['reasoning']['type'] != by_id[cid]['reasoning']['type']}
    report = {
        'corrected': sorted(fixed), 'retyped': dict(sorted(retyped.items())),
        'rerouted': sorted(cid for cid, row in fixed.items()
                           if row['reasoning']['expectedRoute']
                           != by_id[cid]['reasoning']['expectedRoute']),
        'notApplied': sorted({str(item['caseId']) for item in payload.get('rejected', [])}),
        'counts': dict(Counter(row['reasoning']['type'] for row in out)),
    }
    return out, report


def same_cases_split(split: Mapping[str, Any], rows: Sequence[Mapping[str, Any]],
                     dataset_path: str, dataset_sha256: str) -> dict[str, Any]:
    """The locked dev/held-out membership, re-counted by the corrected reasoning types."""
    if split.get('schemaVersion') != SPLIT_SCHEMA:
        raise ValueError('unsupported split file')
    kinds = {str(row['caseId']): str(row['reasoning']['type']) for row in rows}
    dev, held_out = list(split['devCaseIds']), list(split['heldOutCaseIds'])
    if sorted(dev + held_out) != sorted(kinds):
        raise ValueError('the split does not cover exactly the corrected dataset')
    return {
        **{key: split[key] for key in ('schemaVersion', 'seed', 'devFraction')},
        'devCaseIds': dev, 'heldOutCaseIds': held_out,
        'devCounts': dict(sorted(Counter(kinds[i] for i in dev).items())),
        'heldOutCounts': dict(sorted(Counter(kinds[i] for i in held_out).items())),
        'membershipFrom': split.get('sourcePath'),
        'sourcePath': dataset_path, 'sourceSha256': dataset_sha256,
    }


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _new(root: Path, path: Path) -> Path:
    target = (root / path).resolve()
    if not target.is_relative_to(root) or target.exists():
        raise ValueError(f'{path} must be a new file inside the repository')
    return target


def build_corrected_files(*, repository_root: Path, dataset: Path, corrections: Path,
                          tree: Path, split: Path, output: Path,
                          split_output: Path) -> dict[str, Any]:
    """Write the corrected dataset, its manifest and the same-membership split (new files)."""
    root = repository_root.resolve()
    target = _new(root, output)
    manifest_path = _new(root, output.with_suffix('.manifest.json'))
    split_target = _new(root, split_output)
    rows = json.loads((root / dataset).read_text('utf-8'))
    tree_payload = json.loads((root / tree).read_text('utf-8'))
    nodes = {str(node['nodeId']): node for document in tree_payload['documents']
             for node in document['nodes']}
    payload = json.loads((root / corrections).read_text('utf-8'))
    fixed, report = apply_corrections(rows, payload, nodes)
    target.write_bytes((json.dumps(fixed, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    relative = target.relative_to(root).as_posix()
    split_payload = same_cases_split(json.loads((root / split).read_text('utf-8')), fixed,
                                     relative, _sha(target))
    split_target.write_bytes(
        (json.dumps(split_payload, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    manifest = {
        'schemaVersion': MANIFEST_SCHEMA, 'datasetPath': relative, 'datasetSha256': _sha(target),
        'splitPath': split_target.relative_to(root).as_posix(), 'splitSha256': _sha(split_target),
        'inputs': {Path(p).as_posix(): _sha(root / p) for p in (dataset, corrections, tree, split)},
        **report,
    }
    manifest_path.write_bytes(
        (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    return manifest

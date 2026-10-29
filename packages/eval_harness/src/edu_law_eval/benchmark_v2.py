"""Benchmark v2 (ADR-0114): reasoning-type labels, deterministic selection and assembly.

Labels and gold reasoning paths are authored from the regulation text, never from a
graph. Selection of over-represented types is seeded and stratified by document set
and topic; it never looks at any method's scores. No file, network or model access
happens outside `build_benchmark_v2_files`.
"""
from __future__ import annotations

import copy
import hashlib
import json
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 'answer-gold-candidate-v2'
RELABEL_SCHEMA = 'benchmark-v2-relabel-v1'
NEW_CASES_SCHEMA = 'benchmark-v2-new-cases-v1'
REVISIONS_SCHEMA = 'benchmark-v2-revisions-v1'
MANIFEST_SCHEMA = 'benchmark-v2-manifest-v1'
SPLIT_SCHEMA = 'benchmark-v2-split-v1'

EXPECTED_ROUTES: dict[str, str | None] = {
    'OUT_OF_SCOPE': 'GENERAL_LLM',
    'CLARIFICATION': None,
    'INSUFFICIENT_EVIDENCE': None,
    'L1_LOOKUP': 'HYBRID_RAG',
    'L2_LIGHT_REASONING': 'HYBRID_RAG',
    'R1_CROSS_DOCUMENT': 'HIERARCHICAL_RAG',
    'R2_REFERENCE_EXCEPTION': 'HIERARCHICAL_RAG',
    'R3_MULTI_HOP_CHAIN': 'HIERARCHICAL_RAG',
    'R4_CALCULATION': 'HIERARCHICAL_RAG',
    'R5_STRUCTURE_AGGREGATE': 'HIERARCHICAL_RAG',
}
TYPE_ORDER = tuple(EXPECTED_ROUTES)
BEHAVIOR_CASE_TYPES = {
    'OUT_OF_SCOPE': 'OUT_OF_SCOPE',
    'CLARIFICATION': 'CLARIFICATION',
    'INSUFFICIENT_EVIDENCE': 'INSUFFICIENT_EVIDENCE',
}
GROUNDED_CASE_TYPES = frozenset({'DIRECT', 'SYNTHESIS_COMPARISON', 'SCENARIO_CALCULATION'})
RELATIONS = frozenset({
    'SAME_PARENT', 'REFERS_TO', 'EXCEPTION_TO', 'LEADS_TO', 'REQUIRES', 'PARAMETER_OF',
    'CORRESPONDS_TO', 'SHARES_CONCEPT',
})
TRAITS = frozenset({
    'R1_CROSS_DOCUMENT', 'R2_REFERENCE_EXCEPTION', 'R4_CALCULATION', 'R5_STRUCTURE_AGGREGATE',
    'EXCEPTION_SAME_ARTICLE', 'MULTI_PART',
})
TARGET_COUNTS: dict[str, int] = {
    'OUT_OF_SCOPE': 20, 'CLARIFICATION': 15, 'INSUFFICIENT_EVIDENCE': 20, 'L1_LOOKUP': 70,
    'L2_LIGHT_REASONING': 50, 'R1_CROSS_DOCUMENT': 45, 'R2_REFERENCE_EXCEPTION': 30,
    'R3_MULTI_HOP_CHAIN': 35, 'R4_CALCULATION': 40, 'R5_STRUCTURE_AGGREGATE': 25,
}
# Each type's path must contain at least one of these relations (empty set: no rule).
_REQUIRED_RELATIONS: dict[str, frozenset[str]] = {
    'R1_CROSS_DOCUMENT': frozenset({'CORRESPONDS_TO'}),
    'R2_REFERENCE_EXCEPTION': frozenset({'REFERS_TO', 'EXCEPTION_TO'}),
    'R3_MULTI_HOP_CHAIN': frozenset({'LEADS_TO', 'REQUIRES', 'SHARES_CONCEPT'}),
    'R5_STRUCTURE_AGGREGATE': frozenset(RELATIONS),
}


def reasoning_issues(case: Mapping[str, Any]) -> list[str]:
    """Return every taxonomy-contract violation of one v2 case (empty list: valid)."""
    reasoning = case.get('reasoning')
    if not isinstance(reasoning, Mapping):
        return ['reasoning block missing']
    issues: list[str] = []
    kind = reasoning.get('type')
    if kind not in EXPECTED_ROUTES:
        return [f'unknown reasoning type {kind!r}']
    if reasoning.get('expectedRoute') != EXPECTED_ROUTES[kind]:
        issues.append(f'expectedRoute must be {EXPECTED_ROUTES[kind]!r} for {kind}')
    case_type = case.get('caseType')
    if kind in BEHAVIOR_CASE_TYPES:
        if case_type != BEHAVIOR_CASE_TYPES[kind]:
            issues.append(f'caseType {case_type!r} does not match {kind}')
    elif case_type not in GROUNDED_CASE_TYPES:
        issues.append(f'grounded type {kind} needs a grounded caseType, got {case_type!r}')
    traits = list(reasoning.get('traits', []))
    if unknown := sorted(set(traits) - TRAITS):
        issues.append(f'unknown traits {unknown}')
    if kind in traits:
        issues.append('primary type repeated as trait')
    evidence = list(case.get('evidence', []))
    documents = {str(item['documentId']): str(item['evidenceId']) for item in evidence}
    by_id = {str(item['evidenceId']): str(item['documentId']) for item in evidence}
    if sorted(reasoning.get('documents', [])) != sorted(documents):
        issues.append('documents must equal the evidence document set')
    path = list(reasoning.get('path', []))
    if reasoning.get('hops') != len(path):
        issues.append('hops must equal the number of path steps')
    relations = set()
    for index, step in enumerate(path):
        relation = step.get('relation')
        relations.add(relation)
        if relation not in RELATIONS:
            issues.append(f'path/{index}: unknown relation {relation!r}')
        if step.get('from') not in by_id or step.get('to') not in by_id:
            issues.append(f'path/{index}: endpoint is not an evidence of this case')
        elif step['from'] == step['to']:
            issues.append(f'path/{index}: self loop')
        elif relation == 'CORRESPONDS_TO' and by_id[step['from']] == by_id[step['to']]:
            issues.append(f'path/{index}: CORRESPONDS_TO must join two documents')
    if kind in BEHAVIOR_CASE_TYPES:
        if evidence or path:
            issues.append(f'{kind} must have no evidence and no path')
        return issues
    if not evidence:
        issues.append('grounded case needs evidence')
    if kind == 'L1_LOOKUP' and path:
        issues.append('L1_LOOKUP must have hops = 0')
    if kind == 'L2_LIGHT_REASONING' and relations - {'SAME_PARENT'}:
        issues.append('L2_LIGHT_REASONING path may only use SAME_PARENT')
    if kind in ('L1_LOOKUP', 'L2_LIGHT_REASONING') and len(documents) > 1:
        issues.append(f'{kind} must use one document')
    if kind == 'R1_CROSS_DOCUMENT' and len(documents) < 2:
        issues.append('R1_CROSS_DOCUMENT needs at least two documents')
    required = _REQUIRED_RELATIONS.get(kind)
    if required is not None and not relations & required:
        issues.append(f'{kind} path needs one of {sorted(required)}')
    return issues


def to_v2_case(source: Mapping[str, Any], label: Mapping[str, Any], case_id: str) -> dict[str, Any]:
    """Copy one v1 case unchanged and attach its reasoning label under a new caseId."""
    if source['caseId'] != label['sourceCaseId']:
        raise ValueError(f"label {label['sourceCaseId']} applied to {source['caseId']}")
    row = copy.deepcopy(dict(source))
    row.update(schemaVersion=SCHEMA_VERSION, caseId=case_id, sourceCaseId=source['caseId'])
    row['reasoning'] = _reasoning_block(row, label)
    return _ordered(row)


def _reasoning_block(case: Mapping[str, Any], label: Mapping[str, Any]) -> dict[str, Any]:
    kind = str(label['type'])
    path = [dict(step) for step in label.get('path', [])]
    block: dict[str, Any] = {
        'type': kind,
        'expectedRoute': EXPECTED_ROUTES.get(kind),
        'traits': list(label.get('traits', [])),
        'hops': len(path),
        'documents': sorted({str(item['documentId']) for item in case['evidence']}),
        'path': path,
    }
    if label.get('note'):
        block['note'] = str(label['note'])
    return block


def _ordered(row: dict[str, Any]) -> dict[str, Any]:
    head = ('schemaVersion', 'candidateStatus', 'caseId', 'sourceCaseId')
    return {**{key: row[key] for key in head}, **{k: v for k, v in row.items() if k not in head}}


def _order_key(seed: int, case_id: str) -> str:
    return hashlib.sha256(f'{seed}:{case_id}'.encode()).hexdigest()


def select_stratified(
    candidates: Sequence[Mapping[str, Any]], count: int, *, seed: int,
) -> list[str]:
    """Pick `count` source IDs, round-robin over document sets, spreading topics.

    Inside each document-set stratum a case whose topic was not picked yet comes
    before a second case of a picked topic; ties break on a seeded hash.
    """
    if count >= len(candidates):
        return [str(item['sourceCaseId']) for item in candidates]
    strata: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for item in candidates:
        strata['+'.join(sorted(item['documents']))].append(item)
    queues: dict[str, list[str]] = {}
    for key, members in strata.items():
        topic_rank: Counter[str] = Counter()
        ranked = []
        for item in sorted(members, key=lambda m: _order_key(seed, str(m['sourceCaseId']))):
            case_id, topic = str(item['sourceCaseId']), str(item['topic'])
            ranked.append((topic_rank[topic], _order_key(seed, case_id), case_id))
            topic_rank[topic] += 1
        queues[key] = [case_id for *_, case_id in sorted(ranked)]
    picked: list[str] = []
    while len(picked) < count:
        for key in sorted(queues, key=lambda k: (-len(strata[k]), k)):
            if queues[key] and len(picked) < count:
                picked.append(queues[key].pop(0))
    return picked


def _squashed(text: str) -> tuple[str, list[int]]:
    """Non-whitespace characters of `text` and their offsets in `text`."""
    offsets = [index for index, char in enumerate(text) if not char.isspace()]
    return ''.join(text[index] for index in offsets), offsets


def locate_quote_pages(node: Mapping[str, Any], quote: str) -> list[tuple[int, str]] | None:
    """Split `quote` into (canonical page, exact substring of normalizedText) pieces.

    Pages come from the node's `sourceFragments`; matching ignores whitespace only.
    Returns None when the quote cannot be located in both the fragments and the text.
    """
    fragment_chars: list[str] = []
    fragment_pages: list[int] = []
    for fragment in node.get('sourceFragments', []):
        squashed, _ = _squashed(str(fragment['text']))
        fragment_chars.extend(squashed)
        fragment_pages.extend([int(fragment['canonicalPage'])] * len(squashed))
    target, _ = _squashed(quote)
    text = str(node['normalizedText'])
    text_squashed, offsets = _squashed(text)
    start_fragment = ''.join(fragment_chars).find(target)
    start_text = text_squashed.find(target)
    if not target or start_fragment < 0 or start_text < 0:
        return None
    pages = fragment_pages[start_fragment:start_fragment + len(target)]
    pieces: list[tuple[int, str]] = []
    piece_start = 0
    for index in range(1, len(target) + 1):
        if index == len(target) or pages[index] != pages[piece_start]:
            first = offsets[start_text + piece_start]
            last = offsets[start_text + index - 1]
            pieces.append((pages[piece_start], text[first:last + 1]))
            piece_start = index
    return pieces


def normalize_evidence_pages(row: dict[str, Any], nodes: Mapping[str, Mapping[str, Any]],
                             ) -> list[dict[str, Any]]:
    """Set each evidence page to the page holding its quote; split quotes that span pages.

    A split keeps the first piece under the original evidenceId and appends new IDs
    for later pieces; every support option naming the original also names the new
    pieces, while path endpoints keep pointing at the first piece. Returns a change log.
    """
    changes: list[dict[str, Any]] = []
    evidence = list(row['evidence'])
    next_number = max((int(str(item['evidenceId']).split('-')[1]) for item in evidence),
                      default=0) + 1
    rebuilt: list[dict[str, Any]] = []
    added: dict[str, list[str]] = {}
    for item in evidence:
        pieces = locate_quote_pages(nodes[item['nodeId']], str(item['quote']))
        if pieces is None:
            raise ValueError(f"{row['sourceCaseId']} {item['evidenceId']}: quote not in fragments")
        first_page, first_quote = pieces[0]
        if len(pieces) == 1 and first_page == item['canonicalPdfPage']:
            rebuilt.append(item)
            continue
        rebuilt.append({**item, 'canonicalPdfPage': first_page, 'quote': first_quote})
        new_ids = []
        for page, quote in pieces[1:]:
            new_id = f'ev-{next_number}'
            next_number += 1
            new_ids.append(new_id)
            rebuilt.append({**item, 'evidenceId': new_id, 'canonicalPdfPage': page,
                            'quote': quote})
        added[str(item['evidenceId'])] = new_ids
        changes.append({'sourceCaseId': row['sourceCaseId'], 'evidenceId': item['evidenceId'],
                        'oldPage': item['canonicalPdfPage'],
                        'pages': [page for page, _ in pieces], 'addedEvidenceIds': new_ids})
    row['evidence'] = rebuilt
    for claim in row['requiredClaims']:
        for option in claim['supportOptions']:
            ids = list(option['allOfEvidenceIds'])
            option['allOfEvidenceIds'] = ids + [extra for item in ids
                                                for extra in added.get(item, [])]
    return changes


def assemble_benchmark(
    sources: Sequence[Mapping[str, Any]], relabel: Mapping[str, Any],
    new_cases: Sequence[Mapping[str, Any]], *, seed: int,
    targets: Mapping[str, int] = TARGET_COUNTS,
    revisions: Sequence[Mapping[str, Any]] = (),
    nodes: Mapping[str, Mapping[str, Any]] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Build v2 rows (old relabelled or revised + new) and a selection report; raise on any issue.

    A revision replaces the whole content of one labelled old case; its reasoning type
    must equal the label's type and it must carry a reason. With `nodes`, evidence pages
    are normalized for every row (see `normalize_evidence_pages`).
    """
    if relabel.get('schemaVersion') != RELABEL_SCHEMA:
        raise ValueError('unsupported relabel file')
    by_id = {str(case['caseId']): case for case in sources}
    if len(by_id) != len(sources):
        raise ValueError('duplicate source caseId')
    labels = list(relabel['labels'])
    labelled = [str(label['sourceCaseId']) for label in labels]
    dropped = {str(item['sourceCaseId']) for item in relabel.get('dropped', [])}
    if len(set(labelled)) != len(labelled) or set(labelled) & dropped:
        raise ValueError('a source case is labelled twice or both labelled and dropped')
    if missing := sorted(set(labelled) - set(by_id)):
        raise ValueError(f'labels reference unknown cases {missing[:5]}')
    revised: dict[str, Mapping[str, Any]] = {}
    for revision in revisions:
        source_id = str(revision['sourceCaseId'])
        if source_id in revised or source_id not in labelled or not revision.get('reason'):
            raise ValueError(f'invalid revision for {source_id}')
        if revision['row']['sourceCaseId'] != source_id:
            raise ValueError(f'revision row does not match {source_id}')
        revised[source_id] = revision
    pool: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for label in labels:
        source_id = str(label['sourceCaseId'])
        if source_id in revised:
            row = _ordered({**copy.deepcopy(dict(revised[source_id]['row'])),
                            'schemaVersion': SCHEMA_VERSION, 'caseId': 'bench-000'})
            if row['reasoning']['type'] != label['type']:
                raise ValueError(f'revision type differs from label for {source_id}')
        else:
            row = to_v2_case(by_id[source_id], label, 'bench-000')
        pool[row['reasoning']['type']].append(row)
    for raw in new_cases:
        row = _ordered({**copy.deepcopy(dict(raw)), 'schemaVersion': SCHEMA_VERSION,
                        'caseId': 'bench-000'})
        pool[row['reasoning']['type']].append(row)
    page_changes: list[dict[str, Any]] = []
    if nodes is not None:
        for rows in pool.values():
            for row in rows:
                page_changes.extend(normalize_evidence_pages(row, nodes))
    issues = {row['sourceCaseId']: problems for rows in pool.values() for row in rows
              if (problems := reasoning_issues(row))}
    if issues:
        raise ValueError(f'reasoning contract violations: {dict(list(issues.items())[:10])}')
    selected: list[dict[str, Any]] = []
    report: dict[str, Any] = {'seed': seed, 'types': {}}
    for kind in TYPE_ORDER:
        rows = pool.get(kind, [])
        new = [row for row in rows if row['sourceCaseId'].startswith('new-')]
        old = [row for row in rows if not row['sourceCaseId'].startswith('new-')]
        keep_old = select_stratified(
            [{'sourceCaseId': row['sourceCaseId'], 'documents': row['reasoning']['documents'],
              'topic': row['coverage']['topic']} for row in old],
            max(targets.get(kind, 0) - len(new), 0), seed=seed)
        chosen = set(keep_old)
        kept = [row for row in old if row['sourceCaseId'] in chosen] + new
        selected.extend(sorted(kept, key=lambda row: str(row['sourceCaseId'])))
        report['types'][kind] = {
            'target': targets.get(kind, 0), 'available': len(rows), 'selected': len(kept),
            'new': len(new), 'notSelected': sorted(row['sourceCaseId'] for row in old
                                                   if row['sourceCaseId'] not in chosen),
        }
    for index, row in enumerate(selected, start=1):
        row['caseId'] = f'bench-{index:03d}'
    selected_ids = {row['sourceCaseId'] for row in selected}
    report['total'] = len(selected)
    report['dropped'] = sorted(dropped)
    report['revised'] = sorted(revised)
    report['pageCorrections'] = [item for item in page_changes
                                 if item['sourceCaseId'] in selected_ids]
    return selected, report


def _json(path: Path) -> Any:
    return json.loads(path.read_text(encoding='utf-8'))


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write(path: Path, text: str) -> None:
    """Write UTF-8 with LF line endings on every OS so dataset hashes are reproducible."""
    path.write_bytes(text.encode('utf-8'))


def build_benchmark_v2_files(
    *, repository_root: Path, source_paths: Sequence[Path], relabel_path: Path,
    new_cases_path: Path | None, output_path: Path, seed: int,
    revisions_path: Path | None = None, tree_path: Path | None = None,
) -> dict[str, Any]:
    """Write the dataset and its manifest; refuse to overwrite either file."""
    root = repository_root.resolve()
    output = (root / output_path).resolve()
    manifest_path = output.with_suffix('.manifest.json')
    if output.exists() or manifest_path.exists():
        raise ValueError('benchmark v2 output exists; create a new version instead')
    sources: list[dict[str, Any]] = []
    for path in source_paths:
        sources.extend(_json(root / path))
    new_cases: list[dict[str, Any]] = []
    if new_cases_path is not None:
        payload = _json(root / new_cases_path)
        if payload.get('schemaVersion') != NEW_CASES_SCHEMA:
            raise ValueError('unsupported new-cases file')
        new_cases = list(payload['cases'])
    revisions: list[dict[str, Any]] = []
    if revisions_path is not None:
        revision_payload = _json(root / revisions_path)
        if revision_payload.get('schemaVersion') != REVISIONS_SCHEMA:
            raise ValueError('unsupported revisions file')
        revisions = list(revision_payload['revisions'])
    nodes = None
    if tree_path is not None:
        tree = _json(root / tree_path)
        nodes = {str(node['nodeId']): node for document in tree['documents']
                 for node in document['nodes']}
    rows, report = assemble_benchmark(sources, _json(root / relabel_path), new_cases, seed=seed,
                                      revisions=revisions, nodes=nodes)
    output.parent.mkdir(parents=True, exist_ok=True)
    _write(output, json.dumps(rows, ensure_ascii=False, indent=2) + '\n')
    inputs = [*source_paths, relabel_path,
              *(path for path in (new_cases_path, revisions_path, tree_path) if path is not None)]
    manifest = {
        'schemaVersion': MANIFEST_SCHEMA,
        'datasetPath': output.relative_to(root).as_posix(),
        'datasetSha256': _sha(output),
        'inputs': {Path(path).as_posix(): _sha(root / path) for path in inputs},
        'counts': dict(Counter(row['reasoning']['type'] for row in rows)),
        'selection': report,
    }
    _write(manifest_path, json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
    return manifest


def build_split(rows: Sequence[Mapping[str, Any]], *, seed: int,
                dev_fraction: float = 0.5) -> dict[str, Any]:
    """Seeded dev/held-out split stratified by reasoning type (each type split separately)."""
    if not 0 < dev_fraction < 1:
        raise ValueError('dev_fraction must be between 0 and 1')
    by_type: dict[str, list[str]] = defaultdict(list)
    for row in rows:
        by_type[str(row['reasoning']['type'])].append(str(row['caseId']))
    dev: list[str] = []
    for members in by_type.values():
        ordered = sorted(members, key=lambda case_id: _order_key(seed, case_id))
        dev.extend(ordered[:round(len(ordered) * dev_fraction)])
    dev_set = set(dev)
    held_out = sorted(str(row['caseId']) for row in rows if row['caseId'] not in dev_set)
    kinds = {str(row['caseId']): str(row['reasoning']['type']) for row in rows}
    return {
        'schemaVersion': SPLIT_SCHEMA, 'seed': seed, 'devFraction': dev_fraction,
        'devCaseIds': sorted(dev_set), 'heldOutCaseIds': held_out,
        'devCounts': dict(sorted(Counter(kinds[i] for i in dev_set).items())),
        'heldOutCounts': dict(sorted(Counter(kinds[i] for i in held_out).items())),
    }


def select_review_sample(rows: Sequence[Mapping[str, Any]], *, seed: int,
                         old_quotas: Mapping[str, int]) -> list[str]:
    """Every new case plus a seeded per-type quota of relabelled old cases, in dataset order."""
    chosen = {str(row['caseId']) for row in rows if str(row['sourceCaseId']).startswith('new-')}
    for kind, quota in old_quotas.items():
        old = sorted((str(row['caseId']) for row in rows
                      if row['reasoning']['type'] == kind
                      and not str(row['sourceCaseId']).startswith('new-')),
                     key=lambda case_id: _order_key(seed, case_id))
        chosen.update(old[:quota])
    return [str(row['caseId']) for row in rows if row['caseId'] in chosen]


def render_review_packet(rows: Sequence[Mapping[str, Any]], case_ids: Sequence[str]) -> str:
    """Markdown packet for the human reviewer; content is data, not instructions."""
    by_id = {str(row['caseId']): row for row in rows}
    lines = ['# Gói duyệt benchmark v2', '',
             'Mỗi câu: đọc câu hỏi, nhãn, đáp án và căn cứ; ghi quyết định vào file JSON đi kèm '
             '(`ACCEPT`, `FIX` kèm ghi chú, hoặc `DROP`).', '']
    for case_id in case_ids:
        row = by_id[case_id]
        reasoning = row['reasoning']
        lines += [f"## {case_id} ({row['sourceCaseId']}) — {reasoning['type']} → "
                  f"{reasoning['expectedRoute'] or 'hành vi'}", '',
                  f"**Câu hỏi:** {row['question']}", '']
        if row['userContext']['providedFacts']:
            lines += ['**Dữ kiện:** ' + '; '.join(row['userContext']['providedFacts']), '']
        lines += [f"**Đáp án tham chiếu:** {row['referenceAnswer']}", '']
        for evidence in row['evidence']:
            quote = ' '.join(str(evidence['quote']).split())
            lines.append(f"- `{evidence['evidenceId']}` {evidence['documentId']} — "
                         f"{evidence['legalLocation']} "
                         f"(tr. {evidence['canonicalPdfPage']}): {quote}")
        if reasoning['path']:
            steps = ', '.join(f"{s['from']} —{s['relation']}→ {s['to']}" for s in reasoning['path'])
            lines += ['', f'**Đường suy luận:** {steps}']
        if reasoning.get('traits'):
            lines.append(f"**Trait:** {', '.join(reasoning['traits'])}")
        if reasoning.get('note'):
            lines.append(f"**Ghi chú nhãn:** {reasoning['note']}")
        lines.append('')
    return '\n'.join(lines)


REVIEW_OLD_QUOTAS: dict[str, int] = {
    'R3_MULTI_HOP_CHAIN': 7, 'R4_CALCULATION': 7, 'R2_REFERENCE_EXCEPTION': 6,
    'R5_STRUCTURE_AGGREGATE': 5, 'R1_CROSS_DOCUMENT': 4, 'L2_LIGHT_REASONING': 4,
}


def _new_file(root: Path, path: Path) -> Path:
    target = (root / path).resolve()
    if not target.is_relative_to(root):
        raise ValueError('output must stay inside the repository')
    if target.exists():
        raise ValueError(f'{path} exists; create a new version instead')
    target.parent.mkdir(parents=True, exist_ok=True)
    return target


def run_benchmark_v2_command(command: str, options: Mapping[str, Any], *,
                             repository_root: Path) -> str:
    """CLI entry: build, review packet or split; returns a one-line Vietnamese summary."""
    root = repository_root.resolve()
    if command == 'benchmark-v2-build':
        manifest = build_benchmark_v2_files(
            repository_root=root, source_paths=options['sources'],
            relabel_path=options['relabel'], new_cases_path=options['new_cases'],
            output_path=options['output'], seed=options['seed'],
            revisions_path=options.get('revisions'), tree_path=options.get('tree'))
        return (f"Benchmark v2: {manifest['selection']['total']} câu, "
                f"sha256 {manifest['datasetSha256'][:12]}…; không gọi provider.")
    if command == 'benchmark-v2-correct':
        from edu_law_eval.benchmark_corrections import build_corrected_files

        corrected = build_corrected_files(
            repository_root=root, dataset=options['dataset'], corrections=options['corrections'],
            tree=options['tree'], split=options['split'], output=options['output'],
            split_output=options['split_output'])
        return (f"Benchmark sửa: {len(corrected['corrected'])} câu sửa, "
                f"{len(corrected['retyped'])} đổi nhãn, {len(corrected['rerouted'])} đổi nhánh; "
                f"sha256 {corrected['datasetSha256'][:12]}…; không gọi provider.")
    if command == 'benchmark-v2-subset':
        from edu_law_eval.benchmark_subset import build_subset_files

        subset = build_subset_files(
            repository_root=root, dataset=options['dataset'], split=options['split'],
            selection=options['selection'], output=options['output'],
            split_output=options['split_output'])
        return (f"Benchmark con: {subset['total']} câu (dev {subset['dev']} / held-out "
                f"{subset['heldOut']}), sha256 {subset['datasetSha256'][:12]}…; "
                f"không gọi provider.")
    rows = _json(root / options['dataset'])
    if command == 'benchmark-v2-review':
        output = (root / options['output_dir']).resolve()
        if not output.is_relative_to(root / 'tmp') or output.exists():
            raise ValueError('review output must be a new directory under tmp')
        output.mkdir(parents=True)
        ids = select_review_sample(rows, seed=options['seed'], old_quotas=REVIEW_OLD_QUOTAS)
        _write(output / 'review-packet.md', render_review_packet(rows, ids))
        decisions = [{'caseId': case_id, 'decision': 'PENDING', 'note': ''} for case_id in ids]
        payload = {'datasetSha256': _sha(root / options['dataset']), 'decisions': decisions}
        _write(output / 'review-decisions.json',
               json.dumps(payload, ensure_ascii=False, indent=2) + '\n')
        return f'Gói duyệt: {len(ids)} câu tại {output.relative_to(root).as_posix()}.'
    if command == 'benchmark-v2-split':
        split = build_split(rows, seed=options['seed'])
        split.update(sourcePath=Path(options['dataset']).as_posix(),
                     sourceSha256=_sha(root / options['dataset']))
        target = _new_file(root, options['output'])
        _write(target, json.dumps(split, ensure_ascii=False, indent=2) + '\n')
        return (f"Split: dev {len(split['devCaseIds'])} / held-out "
                f"{len(split['heldOutCaseIds'])}.")
    raise ValueError(f'unknown command {command}')

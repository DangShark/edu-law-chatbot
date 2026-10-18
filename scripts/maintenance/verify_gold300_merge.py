"""Check the combined records against exact source bytes, even after deletion."""
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from jsonschema import Draft202012Validator
from edu_law_eval.development_quality_check import load_candidate_cases,evidence_requirement_groups

R=Path(__file__).resolve().parents[2];MP=R/'docs/operations/gold-300-merge-20261006.manifest.json'
def sha(raw):return hashlib.sha256(raw).hexdigest()
def dump(p,obj):p.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
m=json.loads(MP.read_text(encoding='utf-8'));p=R/m['dataset']['path'];cs=load_candidate_cases(p)
assert sha(p.read_bytes())==m['dataset']['sha256']
sp=R/m['schema']['path'];assert sha(sp.read_bytes())==m['schema']['sha256']
v=Draft202012Validator(json.loads(sp.read_text(encoding='utf-8')))
assert len(cs)==300
assert [z['caseId'] for z in cs]==[f'pilot-{i:03}' for i in range(1,301)]
assert len(m['caseIdMapping'])==300
source_checks=[]
for segment in m['segments']:
 rows=m['caseIdMapping'][segment['startPosition']-1:segment['endPosition']]
 records=deepcopy(cs[segment['startPosition']-1:segment['endPosition']])
 assert len(records)==len(rows)==segment['caseCount']
 for position,(c,row) in enumerate(zip(records,rows,strict=True),segment['startPosition']):
  assert row['position']==position and row['sourcePosition']==position-segment['startPosition']+1
  assert row['sourcePath']==segment['sourcePath'] and row['newCaseId']==c['caseId']
  c['caseId']=row['oldCaseId']
 reconstructed=(json.dumps(records,ensure_ascii=False,indent=2)+'\n').encode('utf-8')
 if segment['originalSerialization']['newline']=='CRLF':reconstructed=reconstructed.replace(b'\n',b'\r\n')
 assert sha(reconstructed)==segment['sourceSha256'],segment['sourcePath']
 source=R/segment['sourcePath']
 if source.exists():assert source.read_bytes()==reconstructed
 source_checks.append({'sourcePath':segment['sourcePath'],'range':[segment['startPosition'],segment['endPosition']],'sourceFileExists':source.exists(),'sourceContentAndBytesReconstructed':'PASS','reconstructedSha256':sha(reconstructed),'contentOutsideCaseIdPreserved':True})
schema_pass=0;groups=0;evidence_count=0
for c in cs:
 assert not list(v.iter_errors(c)),c['caseId'];schema_pass+=1
 ids={e['evidenceId'] for e in c['evidence']};assert len(ids)==len(c['evidence'])
 refs={eid for cl in c['requiredClaims'] for op in cl['supportOptions'] for eid in op['allOfEvidenceIds']}
 assert refs==ids and len({cl['claimId'] for cl in c['requiredClaims']})==len(c['requiredClaims'])
 if ids:groups+=len(evidence_requirement_groups(c))
 else:assert c['caseType'] in {'CLARIFICATION','INSUFFICIENT_EVIDENCE'}
 evidence_count+=len(ids)
lock_info=m['v8ApprovalLock'];lock_paths=[R/lock_info['originalPath'],R/lock_info['archivePath']]
lock=[x for x in lock_paths if x.exists()];assert len(lock)==1
assert sha(lock[0].read_bytes())==lock_info['sha256']
approval=json.loads(lock[0].read_text(encoding='utf-8'));assert approval['approval']['status']=='APPROVED_BY_USER'
assert approval['dataset']['sha256']==m['segments'][1]['sourceSha256']
result={'task':'T95','status':'PASS','dataset':m['dataset'],'caseCount':300,'caseIdsUniqueSequential':True,'schemaPass':schema_pass,'contentOutsideCaseIdPreserved':True,'order':'pilot200 v2 1-200; v8 201-250; v9 251-300','sourceSegments':source_checks,'groundedCases':sum(bool(c['evidence']) for c in cs),'caseTypeCounts':dict(Counter(c['caseType'] for c in cs)),'evidenceEntries':evidence_count,'groundedClaimGroups':groups,'claimEvidenceReferencesValid':True,'v8ApprovalLockBytesPreserved':True,'mergedApprovalNotPromoted':True,'sourceFilesDeleted':all(not x['sourceFileExists'] for x in source_checks),'modelOrNetworkCalls':0,'newBenchmarkScores':False}
assert result['groundedCases']==268 and result['caseTypeCounts']['CLARIFICATION']==11 and result['caseTypeCounts']['INSUFFICIENT_EVIDENCE']==21
dump(R/'docs/operations/gold-300-merge-20261006.verification.json',result)
print(json.dumps(result,ensure_ascii=False,indent=2))

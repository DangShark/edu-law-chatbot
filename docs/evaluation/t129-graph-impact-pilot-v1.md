# T129 — Graph impact, pilot12×5

15/10/2026. **USER_APPROVED_ENVELOPE / DEVELOPMENT_ONLY.** Approved via chat:
12 metadata-stratified cases, 5 conditions, at most1920 Qwen calls and240
official DeepSeek judge attempts. Not authority to rerun any previous batch.

Question: do source-reviewed graph/label/vector corrections change retrieval
and final answer quality under the unchanged common pipeline? Do not change
router, generation, clarification, verifier, scoring, corpus/gold or feature flags.

## Inputs and conditions

Use the existing T121A development50 sample, select4 each DIRECT,
SYNTHESIS_COMPARISON and SCENARIO_CALCULATION with random seed20261015 after
sorting by caseId. Freeze before examining new outputs. Reused development,
not held-out or an independent confirmation of superiority. Gold300 not re-reviewed.

Conditions: `N_HYBRID` native dense+BM25+RRF baseline through common answer
pipeline; `T_OLD`/`A_OLD` forced Hierarchy/actual router using original
`bookrag-aiteamvn-2048-v1`; `T_NEW`/`A_NEW` using T128
`bookrag-aiteamvn-2048-v1-full-reviewed-20261015`. T127 parent included only in
offline retrieval replay. Tree/citation text identical; legal changes not allowed.
Baseline keeps native chunks/rank/algorithm and the same common heading/citation
bridge, top_k100 and36KB budget as T121A, not Adaptive's retriever or selector.

Fresh query-time Qwen3.5-4B through EmpirioLabs for every condition; temperature0,
thinking/websearch disabled, decision/planner1024, fast8192, deep16384,
rerank2048/support4096 inactive, timeout240seconds, transport retry0.
Shared common workflow v3 and DEEP_NON_THINKING generation. Experimental profiles
remain OFF. Typed release override used only at trusted factory boundary;
default API pointer remains T128. Execute release blocks serially to avoid local
Qdrant locks/duplicate encoder memory; freeze block and within-block order from
seed. Temporal block/provider nondeterminism is a limitation, not a causal proof.

## Independent reservations and stops

60 workflows total,32 physical Qwen calls/workflow,1920 total,8h. New exclusive
reservation/freeze; no whole-case retry, resume, reset or cap transfer. Drift
in sources/config/schema/model, invalid role, auth/config error or unexpected
runtime contract stops; transport errors stop at streak3. Model output errors
handled by the unchanged workflow are measured outcomes, not a reason to rewrite
the prompt and retry. Save every planned NOT_RUN row after stop. Do not infer
empty context from a transport failure as a retrieval-quality failure.

Saved-only blinded PRE/POST judgment:120 stage inputs, max2attempts/input and240
physical calls total, separate8h reservation. Official DeepSeek `deepseek-flash`,
temperature0/thinkingdisabled/max_tokens2048. Existing LEGACY judge/rubric, exact
prompt dedupe permitted with lineage; judge remains PROVISIONAL_UNCALIBRATED.
No model/provider switch, calibration relabeling or selective rejudgment.

## Measurement and decision

Use existing scorer for Recall@5/MRR@5/finalContextRecall, preserving raw
retrieval and post-gate final context separately. Score all12 per condition;
workflow error/nonanswer is not dropped, judge missing remains unknown. Report
citation/reasoning/conclusion and Strict PRE/POST, errors/calls/tokens/latency.
Primary contrasts T_NEW−T_OLD, A_NEW−A_OLD, A_NEW−N_HYBRID; descriptive paired
per-case wins/losses/ties, existing family bootstrap10000 at95% and adjusted
99.1667% for3 contrasts×2 primary metrics (Recall@5 and Strict POST). No scorer
or statistics change. No hypothesis/quality bar tuned to
observed scores; no superiority conclusion from this small development pilot.

Offline saved-plan replay on development50 holds plan and query embeddings
constant across graph releases; never feed reference answer/evidence to retrieval.
It isolates data-dependent retrieval, not router/planner/generator improvements.
Source-review score disagreements and classify retrieval vs clarification vs
generation vs verifier/judge faults before proposing one next intervention.
Negative/inconclusive outcomes are retained, not followed by an automatic sweep.

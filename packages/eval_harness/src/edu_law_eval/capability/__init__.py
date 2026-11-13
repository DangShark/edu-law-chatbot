"""Shared scorer for the capability-v1 benchmark (ADR-0121, F26).

One scorer for Adaptive and every baseline. Systems only emit raw run records
(``run_contract``). The ADR-0119 answer judge grades citation, reasoning and conclusion
(Overall = their mean) with the F10 required evidence and F09 REQUIRED claims; T9 is scored
by the meaning judge; evidence recall in the final context and router accuracy are reported
beside them. See ``docs/specs/capability-v1-scoring-spec.md``.
"""

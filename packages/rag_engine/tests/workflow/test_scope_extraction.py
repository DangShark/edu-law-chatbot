"""F28.2: regex scope first, one validated Qwen extraction when a scope cue is left unused."""

import asyncio
import json
from pathlib import Path

import pytest
from edu_law_rag.providers.chat import (
    ProviderRequestError,
    ProviderResponseCode,
    ProviderResponseError,
)
from edu_law_rag.providers.workflow import FakeJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence, RetrievalMethod, RetrievalRequest
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.engine import AdaptiveWorkflow
from edu_law_rag.workflow.question_scope import (
    DOCUMENTS,
    ScopeExtraction,
    ScopeExtractionStatus,
    analyze_question,
    unresolved_scope_cues,
)
from edu_law_rag.workflow.scope_extraction import (
    ScopeExtractor,
    _Extraction,
    validated_extraction,
)
from edu_law_rag.workflow.version_plan import VersionMode, resolve_version_plan

D10, D14, D22 = DOCUMENTS
NOT_NEEDED = ScopeExtraction(ScopeExtractionStatus.NOT_NEEDED)
Q1 = "Theo quy chế đào tạo đại học năm 2022 của ĐHQGHN, 1 tín chỉ bằng bao nhiêu giờ?"
Q3 = ("So sánh điều kiện tốt nghiệp giữa sinh viên nhập học năm 2012 và sinh viên nhập học "
      "năm 2023.")


def _extracted(*, named: tuple[str, ...] = (), years: tuple[int, ...] = ()) -> ScopeExtraction:
    return ScopeExtraction(ScopeExtractionStatus.EXTRACTED, named_documents=named,
                           admission_years=years)


def _payload(regulations: list[dict[str, str]] = (),  # type: ignore[assignment]
             years: list[dict[str, object]] = ()) -> str:  # type: ignore[assignment]
    return json.dumps({"regulations": list(regulations), "admissionYears": list(years)},
                      ensure_ascii=False)


# --- F28.A / F28.B reproductions -------------------------------------------------------------

def test_q1_long_regulation_name_reverts_to_three_documents_without_extraction() -> None:
    assert analyze_question(Q1, QuestionContext()).document_ids == DOCUMENTS  # measured bug
    assert unresolved_scope_cues(Q1) == ("YEAR:2022",)
    fixed = analyze_question(Q1, QuestionContext(), _extracted(named=(D22,)))
    assert fixed.document_ids == (D22,)
    assert fixed.context.document_id == D22
    assert fixed.explicit_documents


def test_q3_every_admission_year_counts_once_the_new_path_is_on() -> None:
    legacy = analyze_question(Q3, QuestionContext())
    assert legacy.document_ids == (D10,)  # measured bug: first admission year only
    analysis = analyze_question(Q3, QuestionContext(), NOT_NEEDED)
    assert analysis.document_ids == (D10, D22)
    assert analysis.admission_documents == (D10, D22)
    assert analysis.applicability_resolved
    plan = resolve_version_plan(Q3, QuestionContext(), scope=NOT_NEEDED)
    assert plan.mode is VersionMode.COMPARE
    assert plan.documents == (D10, D22)


def test_two_admission_years_of_one_regulation_stay_a_single_scope() -> None:
    question = "Em nhập học năm 2016, em gái em nhập học năm 2019; có cùng quy định không?"
    analysis = analyze_question(question, QuestionContext(), NOT_NEEDED)
    assert analysis.document_ids == (D14,)
    assert analysis.context.admission_year == 2016


# --- the regex path is unchanged where it already worked --------------------------------------

@pytest.mark.parametrize("question", [
    "Theo quy chế 2014, sinh viên bị buộc thôi học khi nào?",
    "Theo QĐ 3626, sinh viên được đăng ký bao nhiêu tín chỉ?",
    "Em nhập học năm 2019, em bị cảnh báo học vụ khi nào?",
    "Em là sinh viên QH-2021, em muốn chuyển ngành thì cần gì?",
    "So sánh học cải thiện giữa quy chế 2010 và quy chế 2022.",
    "Năm 2012 em bị cảnh báo học vụ, em có bị buộc thôi học không?",
    "Khi nào sinh viên bị buộc thôi học?",
])
def test_single_cue_questions_keep_the_regex_result(question: str) -> None:
    legacy = analyze_question(question, QuestionContext())
    new = analyze_question(question, QuestionContext(), NOT_NEEDED)
    assert new.document_ids == legacy.document_ids
    assert new.context == legacy.context
    assert new.applicability_resolved == legacy.applicability_resolved


@pytest.mark.parametrize(("question", "scope"), [
    (Q1, _extracted(named=(D22,))),
    (Q3, NOT_NEEDED),
    ("Em đỗ đại học năm 2023, em phải đăng ký bao nhiêu tín chỉ?", _extracted(years=(2023,))),
    ("Sinh viên trúng tuyển năm 2011, 2017 và 2024 theo thang điểm nào?",
     _extracted(years=(2011, 2017, 2024))),
    ("Em nhập học năm 2020 nhưng theo quy chế đào tạo năm 2022 thì sao?",
     _extracted(named=(D22,), years=(2020,))),
])
def test_reanalysing_the_normalized_context_keeps_the_scope(
    question: str, scope: ScopeExtraction,
) -> None:
    """Router, clarification and retrieval re-analyse the normalized context."""
    first = analyze_question(question, QuestionContext(), scope)
    again = analyze_question(question, first.context, scope)
    assert again.document_ids == first.document_ids
    assert again.applicability_resolved == first.applicability_resolved


def test_a_named_regulation_still_decides_over_an_admission_year() -> None:
    question = "Em nhập học năm 2020 nhưng theo quy chế đào tạo năm 2022 thì sao?"
    analysis = analyze_question(question, QuestionContext(), _extracted(named=(D22,)))
    assert analysis.document_ids == (D22,)
    assert analysis.context.admission_year == 2020  # applicability context is kept


def test_extraction_cannot_name_a_document_outside_the_corpus() -> None:
    with pytest.raises(ValueError, match="locked corpus"):
        ScopeExtraction(ScopeExtractionStatus.EXTRACTED, named_documents=("vnu_other",))


# --- the cue detector ------------------------------------------------------------------------

@pytest.mark.parametrize("question", [
    "Theo quy chế 2022, 1 tín chỉ bằng bao nhiêu giờ?",
    "Quyết định 3079/QĐ-ĐHQGHN quy định hình thức đánh giá nào?",
    "Em nhập học năm 2019, em bị cảnh báo khi nào?",
    "Sau khi bị cảnh báo, theo quy chế thì sinh viên cần làm gì cụ thể?",
    "Khi nào sinh viên bị buộc thôi học?",
])
def test_no_call_when_the_regexes_used_every_cue(question: str) -> None:
    assert unresolved_scope_cues(question) == ()


@pytest.mark.parametrize(("question", "cue"), [
    ("Theo Quyết định số 3626/QĐ-ĐHQGHN, sinh viên được bảo lưu khi nào?", "DECISION:3626"),
    ("theo quy che 2022 thi sinh vien bi canh bao khi nao", "YEAR:2022"),
    ("Theo quy chế đào tạo mới nhất, sinh viên bị buộc thôi học khi nào?",
     "QUALIFIED_REGULATION"),
    ("Khóa 2015 khác gì so với khóa 2022 về chuyển ngành?", "MULTIPLE_ADMISSION_YEARS"),
])
def test_an_unused_cue_asks_for_extraction(question: str, cue: str) -> None:
    assert cue in unresolved_scope_cues(question)


# --- validation of the model output ----------------------------------------------------------

def _validate(question: str, content: str) -> ScopeExtraction:
    return validated_extraction(_Extraction.model_validate_json(content), question, ("cue",))


def test_quotes_must_come_from_the_question_and_carry_the_value() -> None:
    result = _validate(Q1, _payload(
        regulations=[{"quote": "quy chế đào tạo đại học năm 2022", "regulation": "3626/2022"},
                     {"quote": "quy chế năm 2014", "regulation": "5115/2014"},  # not quoted
                     {"quote": "đào tạo đại học", "regulation": "3079/2010"}],  # no mark
        years=[{"quote": "năm 2022", "year": 2021}],  # value not in quote
    ))
    assert result.named_documents == (D22,)
    assert result.admission_years == ()
    assert result.rejected == 3
    assert result.rejections == ("regulation:5115/2014:NOT_QUOTED",
                                 "regulation:3079/2010:VALUE_NOT_IN_QUOTE",
                                 "admission:2021:VALUE_NOT_IN_QUOTE")


def test_academic_years_are_not_admission_years() -> None:
    question = "Trong học kỳ 1 năm học 2023-2024, em có được học cải thiện không?"
    result = _validate(question, _payload(years=[{"quote": "năm học 2023-2024", "year": 2023}]))
    assert result.admission_years == ()
    assert result.rejections == ("admission:2023:ACADEMIC_YEAR",)


def test_latest_maps_to_the_newest_regulation_and_unaccented_quotes_match() -> None:
    latest = _validate("Theo quy chế đào tạo mới nhất thì sao?", _payload(
        regulations=[{"quote": "quy chế đào tạo mới nhất", "regulation": "LATEST"}]))
    assert latest.named_documents == (D22,)
    unaccented = _validate("Em nhap hoc nam 2020 thi sao?", _payload(
        years=[{"quote": "nhập học năm 2020", "year": 2020}]))
    assert unaccented.admission_years == (2020,)


# --- the extractor call ----------------------------------------------------------------------

def test_extractor_makes_no_call_without_an_unused_cue() -> None:
    provider = FakeJsonChatProvider(model="t", responses=[])
    result = asyncio.run(ScopeExtractor(provider).extract("Theo quy chế 2022 thì sao?"))
    assert result.status is ScopeExtractionStatus.NOT_NEEDED
    assert provider.calls == ()


def test_extractor_merges_a_valid_answer() -> None:
    provider = FakeJsonChatProvider(model="t", responses=[_payload(
        regulations=[{"quote": "quy chế đào tạo đại học năm 2022", "regulation": "3626/2022"}])])
    result = asyncio.run(ScopeExtractor(provider).extract(Q1))
    assert result.status is ScopeExtractionStatus.EXTRACTED
    assert result.named_documents == (D22,)
    assert result.cues == ("YEAR:2022",)
    assert len(provider.calls) == 1


@pytest.mark.parametrize(("responses", "cause"), [
    (["not json", "still not json"], "INVALID_OUTPUT"),
    ([ProviderRequestError("down")], "PROVIDER_FAILED"),
    ([ProviderResponseError("cut", code=ProviderResponseCode.TRUNCATED)], "INVALID_OUTPUT"),
])
def test_extractor_failure_keeps_the_regex_result(responses: list[object], cause: str) -> None:
    provider = FakeJsonChatProvider(model="t", responses=responses)  # type: ignore[arg-type]
    result = asyncio.run(ScopeExtractor(provider).extract(Q1))
    assert result.status is ScopeExtractionStatus.FALLBACK
    assert result.fallback_cause == cause
    assert analyze_question(Q1, QuestionContext(), result).document_ids == DOCUMENTS


def test_an_unexpected_envelope_error_is_not_swallowed() -> None:
    provider = FakeJsonChatProvider(model="t", responses=[ProviderResponseError("envelope")])
    with pytest.raises(ProviderResponseError):
        asyncio.run(ScopeExtractor(provider).extract(Q1))


# --- one extraction per request reaches retrieval and the trace --------------------------------

class _Recording:
    def __init__(self) -> None:
        self.requests: list[RetrievalRequest] = []

    async def retrieve(self, request: RetrievalRequest) -> tuple[Evidence, ...]:
        self.requests.append(request)
        return (Evidence(node_id="proof", document_id=D22, text="Căn cứ.",
                         hierarchy_path=("Điều 1",), page_start=1, page_end=1, score=1,
                         retrieval_methods=(RetrievalMethod.DENSE,)),)


class _UnusedSources:
    def resolve(self, node_id: str) -> None:
        raise AssertionError("not used by the retrieval boundary")


@pytest.mark.parametrize("forced", ["bookrag_only", "hybrid_only"])
def test_forced_arms_share_the_extracted_scope(forced: str) -> None:
    extraction = FakeJsonChatProvider(model="scope", responses=[_payload(
        regulations=[{"quote": "quy chế đào tạo đại học năm 2022", "regulation": "3626/2022"}])])
    retriever = _Recording()
    workflow = AdaptiveWorkflow(
        provider=FakeJsonChatProvider(model="t", responses=[]), retriever=retriever,
        sources=_UnusedSources(), hybrid_retriever=retriever,
        scope_extractor=ScopeExtractor(extraction))
    run = asyncio.run(workflow.retrieve(Q1, QuestionContext(), request_id="r",
                                        **{forced: True}))
    assert {request.document_ids for request in retriever.requests} == {(D22,)}
    assert len(extraction.calls) == 1
    assert run.trace.scope_extraction is not None
    assert run.trace.scope_extraction.status == "EXTRACTED"
    assert run.trace.scope_extraction.named_document_ids == (D22,)


def test_without_an_extractor_the_trace_and_scope_are_unchanged() -> None:
    retriever = _Recording()
    workflow = AdaptiveWorkflow(provider=FakeJsonChatProvider(model="t", responses=[]),
                                retriever=retriever, sources=_UnusedSources())
    run = asyncio.run(workflow.retrieve(Q1, QuestionContext(), request_id="r",
                                        bookrag_only=True))
    assert retriever.requests[0].document_ids == DOCUMENTS
    assert run.trace.scope_extraction is None


# --- contract: router and clarification read the same request scope ----------------------------

def test_router_payload_and_context_use_the_request_scope() -> None:
    from edu_law_rag.workflow.routing import RoutingAgent

    provider = FakeJsonChatProvider(model="r", responses=[
        '{"route":"HYBRID_RAG","confidence":0.9,"reason":"DIRECT_PROVISION"}'] * 2)
    agent = RoutingAgent(provider)
    legacy = asyncio.run(agent.route(Q1, QuestionContext()))
    scoped = asyncio.run(agent.route(Q1, QuestionContext(), scope=_extracted(named=(D22,))))
    payloads = [json.loads(call[1].content) for call in provider.calls]
    assert payloads[0]["documentScope"] == list(DOCUMENTS)
    assert payloads[1]["documentScope"] == [D22]
    assert legacy.normalized_context.document_id is None
    assert scoped.normalized_context.document_id == D22


def test_clarification_normalizes_with_the_request_scope() -> None:
    from edu_law_rag.workflow.clarification import ClarificationAgent, ClarificationProfile

    agent = ClarificationAgent(FakeJsonChatProvider(model="c", responses=[]),
                               profile=ClarificationProfile.APPLICABILITY_V1)
    decision = asyncio.run(agent.evaluate(Q3, QuestionContext(), scope=NOT_NEEDED))
    assert not decision.required
    # Two cohorts under different regulations: no single regulation is forced on the context.
    assert decision.normalized_context.document_id is None
    assert analyze_question(Q3, decision.normalized_context, NOT_NEEDED).document_ids == (D10, D22)


def test_the_runtime_flag_is_validated_and_off_by_default(tmp_path: Path) -> None:
    from edu_law_rag.providers.chat import ProviderSettingsError
    from edu_law_rag.workflow.runtime import (
        RESEARCH_PROFILE_V7_ENVIRONMENT,
        build_workflow_runtime,
    )

    with pytest.raises(ProviderSettingsError, match="Invalid ADAPTIVE_SCOPE_EXTRACTION"):
        build_workflow_runtime(tmp_path, {"ADAPTIVE_SCOPE_EXTRACTION": "ALWAYS"})
    # Profiles measured before F28.2 keep the regex-only scope.
    assert "ADAPTIVE_SCOPE_EXTRACTION" not in RESEARCH_PROFILE_V7_ENVIRONMENT


def test_trace_dump_keeps_its_shape_while_the_step_is_off() -> None:
    from edu_law_rag.workflow.contracts import ScopeExtractionTrace, WorkflowTrace

    assert "scopeExtraction" not in WorkflowTrace().model_dump(by_alias=True, mode="json")
    on = WorkflowTrace(scope_extraction=ScopeExtractionTrace(status="NOT_NEEDED"))
    assert on.model_dump(by_alias=True, mode="json")["scopeExtraction"]["status"] == "NOT_NEEDED"


# --- F28.2g: an unnumbered mention is kept for the newest regulation only -----------------------

@pytest.mark.parametrize("code", ["LATEST", "3626/2022"])
def test_an_unnumbered_newest_mention_is_kept_whatever_code_the_model_used(code: str) -> None:
    question = "Theo quy chế đào tạo mới nhất của ĐHQGHN, sinh viên bị buộc thôi học khi nào?"
    result = _validate(question, _payload(
        regulations=[{"quote": "quy chế đào tạo mới nhất", "regulation": code}]))
    assert result.named_documents == (D22,)
    assert result.rejections == ()


@pytest.mark.parametrize(("question", "mention"), [
    # no regulation word in the quote
    ("Sinh viên mới nhất có được học vượt không?",
     {"quote": "mới nhất", "regulation": "LATEST"}),
    # the quote dates another regulation
    ("Quy chế năm 2014 còn hiệu lực không?",
     {"quote": "Quy chế năm 2014", "regulation": "LATEST"}),
    # an older regulation always needs its year or number
    ("Quy chế ban hành đầu tiên quy định gì?",
     {"quote": "Quy chế ban hành đầu tiên", "regulation": "3079/2010"}),
    ("Quy chế cũ quy định gì?", {"quote": "Quy chế cũ", "regulation": "5115/2014"}),
])
def test_unnumbered_mentions_stay_rejected_otherwise(question: str,
                                                     mention: dict[str, str]) -> None:
    result = _validate(question, _payload(regulations=[mention]))
    assert result.named_documents == ()
    assert result.rejections == (f"regulation:{mention['regulation']}:VALUE_NOT_IN_QUOTE",)



# --- F28.2j: the FULL_V1 prompt (evaluation only) ---------------------------------------------

def test_the_helper_schema_is_unchanged_and_full_adds_oldest_and_study_years() -> None:
    from edu_law_rag.workflow.scope_extraction import ScopePromptProfile, _schema

    helper = _schema()
    assert set(helper["properties"]) == {"regulations", "admissionYears"}
    assert "OLDEST" not in helper["properties"]["regulations"]["items"]["properties"][
        "regulation"]["enum"]
    full = _schema(ScopePromptProfile.FULL_V1)
    assert full["required"] == ["regulations", "admissionYears", "studyYears"]
    assert "OLDEST" in full["properties"]["regulations"]["items"]["properties"][
        "regulation"]["enum"]


def test_oldest_and_study_years_are_validated_like_the_rest() -> None:
    question = "Năm học 2011–2012 em bị cảnh báo, quy chế đầu tiên quy định thế nào?"
    result = _validate(question, json.dumps({
        "regulations": [{"quote": "quy chế đầu tiên", "regulation": "OLDEST"},
                        {"quote": "quy chế đầu tiên", "regulation": "3079/2010"}],
        "admissionYears": [],
        "studyYears": [{"quote": "Năm học 2011–2012", "year": 2011},
                       {"quote": "năm 2013", "year": 2013}],
    }, ensure_ascii=False))
    assert result.named_documents == (D10,)
    assert result.study_years == (2011,)
    assert result.rejections == ("regulation:3079/2010:VALUE_NOT_IN_QUOTE", "study:2013:NOT_QUOTED")


def test_the_full_prompt_is_sent_with_its_schema() -> None:
    from edu_law_rag.workflow.scope_extraction import PROMPT_FULL_V1, ScopePromptProfile

    provider = FakeJsonChatProvider(model="t", responses=[json.dumps(
        {"regulations": [], "admissionYears": [], "studyYears": []})])
    payload = asyncio.run(ScopeExtractor(provider, ScopePromptProfile.FULL_V1).propose(Q1))
    assert payload.study_years == []
    assert provider.calls[0][0].content == PROMPT_FULL_V1



# --- F28.3: regex and Qwen always both ----------------------------------------------------------

def test_one_quote_given_to_several_regulations_names_none_of_them() -> None:
    question = "Hãy so sánh quy định về đăng ký học phần trong cả ba quy chế."
    result = _validate(question, _payload(regulations=[
        {"quote": "cả ba quy chế", "regulation": code}
        for code in ("3079/2010", "5115/2014", "3626/2022")]))
    assert result.named_documents == ()
    assert result.rejections == tuple(f"regulation:{code}:COLLECTIVE"
                                      for code in ("3079/2010", "5115/2014", "3626/2022"))
    assert analyze_question(question, QuestionContext(), result).document_ids == DOCUMENTS


def test_a_listed_regulation_with_its_own_quote_is_kept() -> None:
    question = "Quy chế 2010, 2014 và 2022 khác nhau ra sao về học kỳ hè?"
    result = _validate(question, _payload(regulations=[
        {"quote": "Quy chế 2010", "regulation": "3079/2010"},
        {"quote": "2014", "regulation": "5115/2014"},
        {"quote": "2022", "regulation": "3626/2022"}]))
    assert result.named_documents == DOCUMENTS


def test_study_years_in_2010_2013_fix_the_oldest_regulation() -> None:
    question = "Trong học kỳ 2 năm học 2010–2011 em thi trượt; khi đó em có bị cảnh báo không?"
    assert analyze_question(question, QuestionContext()).document_ids == DOCUMENTS
    scope = ScopeExtraction(ScopeExtractionStatus.EXTRACTED, study_years=(2010, 2011))
    analysis = analyze_question(question, QuestionContext(), scope)
    assert analysis.document_ids == (D10,)
    assert analyze_question(question, analysis.context, scope).document_ids == (D10,)
    later = ScopeExtraction(ScopeExtractionStatus.EXTRACTED, study_years=(2015,))
    assert analyze_question(question, QuestionContext(), later).document_ids == DOCUMENTS


def test_always_mode_calls_even_when_the_regexes_used_every_cue() -> None:
    from edu_law_rag.workflow.scope_extraction import PROMPT_FULL_V2, ScopePromptProfile

    provider = FakeJsonChatProvider(model="t", responses=[json.dumps(
        {"regulations": [{"quote": "quy chế 2022", "regulation": "3626/2022"}],
         "admissionYears": [], "studyYears": []})])
    extractor = ScopeExtractor(provider, ScopePromptProfile.FULL_V2, always=True)
    result = asyncio.run(extractor.extract("Theo quy chế 2022 thì sao?"))
    assert result.status is ScopeExtractionStatus.EXTRACTED
    assert result.cues == ()
    assert provider.calls[0][0].content == PROMPT_FULL_V2
    assert "Ví dụ" not in PROMPT_FULL_V2  # the FULL_V1 examples leaked into answers


def test_the_always_profile_is_a_valid_runtime_value(tmp_path: Path) -> None:
    from edu_law_rag.workflow.runtime import _scope_extractor
    from edu_law_rag.workflow.scope_extraction import ScopeExtractionProfile

    class Providers:
        planner = FakeJsonChatProvider(model="p", responses=[])

    extractor = _scope_extractor(ScopeExtractionProfile.QWEN_ALWAYS_V1, Providers())
    assert extractor is not None and extractor.always
    assert _scope_extractor(ScopeExtractionProfile.OFF, Providers()) is None


def test_the_served_profile_runs_regex_and_qwen_full_v1_always() -> None:
    """F28.3b (user 14/11): planner (no thinking) + FULL_V1, always; V7 keeps regex only."""
    from edu_law_rag.workflow.runtime import (
        RESEARCH_PROFILE_ENVIRONMENT,
        RESEARCH_PROFILE_V7_ENVIRONMENT,
        _scope_extractor,
    )
    from edu_law_rag.workflow.scope_extraction import (
        PROMPT_FULL_V1,
        ScopeExtractionProfile,
        ScopePromptProfile,
    )

    served = ScopeExtractionProfile(RESEARCH_PROFILE_ENVIRONMENT["ADAPTIVE_SCOPE_EXTRACTION"])
    assert served is ScopeExtractionProfile.QWEN_ALWAYS_V2
    assert "ADAPTIVE_SCOPE_EXTRACTION" not in RESEARCH_PROFILE_V7_ENVIRONMENT

    planner = FakeJsonChatProvider(model="p", responses=[json.dumps(
        {"regulations": [{"quote": "Cả ba quy chế", "regulation": code}
                         for code in ("3079/2010", "5115/2014", "3626/2022")],
         "admissionYears": [], "studyYears": []})])

    class Providers:
        pass

    providers = Providers()
    providers.planner = planner  # type: ignore[attr-defined]
    served_extractor = _scope_extractor(served, providers)
    assert served_extractor is not None and served_extractor.always
    assert served_extractor.prompt is ScopePromptProfile.FULL_V1
    # The runtime wraps a sync provider; the async fake is called directly with the same setup.
    extractor = ScopeExtractor(planner, served_extractor.prompt, always=served_extractor.always)
    question = "Cả ba quy chế quy định gì về học lại?"
    result = asyncio.run(extractor.extract(question))
    assert planner.calls[0][0].content == PROMPT_FULL_V1
    # The collective-reference check is kept with FULL_V1: nothing is mapped to one regulation.
    assert result.named_documents == ()
    assert analyze_question(question, QuestionContext(), result).document_ids == DOCUMENTS

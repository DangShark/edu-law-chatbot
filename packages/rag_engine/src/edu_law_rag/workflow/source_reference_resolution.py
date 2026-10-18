"""Reference-wire adapter inside the existing two-attempt decision boundary."""

from collections.abc import Callable

from edu_law_rag.providers.chat import ChatMessage, ProviderResponseCode, ProviderResponseError
from edu_law_rag.providers.diagnostics import OutputConstraintError
from edu_law_rag.providers.workflow import AsyncJsonChatProvider
from edu_law_rag.retrieval.contracts import Evidence
from edu_law_rag.workflow.clarification import ClarificationDecision
from edu_law_rag.workflow.clarification_grounding import (
    RELEASE_POLICY,
    SYSTEM,
    GroundedClarificationDecision,
)
from edu_law_rag.workflow.contracts import QuestionContext
from edu_law_rag.workflow.grounded import SourceLookup
from edu_law_rag.workflow.source_presentation import serialize_source_payload
from edu_law_rag.workflow.source_reference_models import (
    CompiledSourceBoundClarificationDecision,
    ReferenceClarificationDecision,
)
from edu_law_rag.workflow.source_references import (
    SourceReferenceReceipt,
    build_source_reference_catalog,
)
from edu_law_rag.workflow.structured import complete_structured


async def resolve_source_references(
    provider: AsyncJsonChatProvider, *, question: str, context: QuestionContext,
    pending: ClarificationDecision, evidence: tuple[Evidence, ...], sources: SourceLookup,
    payload: dict[str, object], valid_shape: Callable[[GroundedClarificationDecision], bool],
    receipts: list[SourceReferenceReceipt] | None,
) -> CompiledSourceBoundClarificationDecision:
    try:
        catalog = build_source_reference_catalog(
            question=question, context=context, pending=pending, evidence=evidence, sources=sources,
        )
    except OutputConstraintError as exc:
        raise ProviderResponseError(
            "Source reference catalog cannot represent selected evidence",
            code=ProviderResponseCode.INVALID_JSON,
        ) from exc
    if receipts is not None:
        receipts.append(catalog.receipt())
    accepted: list[CompiledSourceBoundClarificationDecision] = []

    def compile_and_validate(wire: ReferenceClarificationDecision) -> bool:
        result = catalog.materialize(wire)
        if valid_shape(result):
            accepted.append(result)
            return True
        return False

    # Change source representation only. All decision policy remains shared.
    system = SYSTEM.replace(
        "dẫn evidenceId/nodeId và quote nguyên văn nhìn\n   thấy trong evidence",
        "chọn sourceRef trong sourceCatalog cho span nguyên văn nhìn\n   thấy trong evidence",
    ) + RELEASE_POLICY.replace(
        "evidenceId/nodeId/quote nguyên văn nhỏ nhất đủ hiểu quy tắc",
        "sourceRef từ sourceCatalog cho span đủ hiểu quy tắc",
    ) + """
SOURCE_REFERENCE_V1 — BIỂU DIỄN CĂN CỨ
Trả catalogId đúng catalog hiện tại. Mỗi requirement có slot, sourceRef, reason;
mỗi release.evidenceRefs chỉ có sourceRef. Không tự tạo evidenceId, nodeId, quote
hoặc trường nguồn khác. Chọn đúng span đủ điều kiện/ngoại lệ cho ý đang xét;
server giữ nguyên văn span đó. Reference hợp lệ chỉ chứng minh vị trí/nguyên văn,
không chứng minh đủ căn cứ hoặc quyết định đúng. Không đổi verdict để hợp schema.
"""
    await complete_structured(
        provider,
        (ChatMessage(role="system", content=system),
         ChatMessage(role="user", content=serialize_source_payload(payload | catalog.payload()))),
        ReferenceClarificationDecision, schema=catalog.wire_schema(),
        valid_shape=compile_and_validate,
        correction_preamble=(
            "\nPhản hồi làm rõ trước sai cấu trúc hoặc căn cứ, chưa phải quyết định hợp lệ. "
            "Đánh giá lại đúng câu hỏi và evidence, không mặc định giữ pending. "
        ),
        shape_instruction=(
            "Giữ catalogId hiện tại; chỉ chọn sourceRef có trong sourceCatalog. "
            "required=true thì answerableConditionally=false, missingSlots có dữ kiện "
            "thiết yếu chưa biết, question khác null và requirements dẫn đúng sourceRef. "
            "required=false thì missingSlots=[], question=null, requirements=[]. "
            "Release/inputQuote vẫn cần chứng minh pending đã được giải quyết đúng ý hỏi; "
            "không bịa dữ kiện hoặc đổi verdict để vượt kiểm tra."
        ),
    )
    # Return the object that passed the full caller/domain callback, not the wire
    # or a second compilation outside complete_structured's correction boundary.
    return accepted[-1]

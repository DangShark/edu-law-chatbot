"""BOOKRAG_V5_EXPERIMENT: immutable second-stage repair for ER JSON responses."""

from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

from edu_law_rag.graph.entities.gradient_journal import CallJournal, ExhaustedModelAttempts
from edu_law_rag.providers.chat import ChatMessage

T = TypeVar("T")

REPAIR_PROMPT_VERSION = "REPAIR_JSON_ONLY_V1"


class RepairingCallJournal:
    def __init__(self, *, base: CallJournal, repair: CallJournal) -> None:
        self.base = base
        self.repair = repair

    @property
    def calls(self) -> int:
        return self.base.calls + self.repair.calls

    def complete(self, messages: tuple[ChatMessage, ...], validate: Callable[[str], T]) -> T:
        try:
            return self.base.complete(messages, validate)
        except ExhaustedModelAttempts:
            if not messages or messages[0].role != "system":
                raise ValueError("repair requires a leading system message") from None
            repair_instruction = (
                f"{REPAIR_PROMPT_VERSION}\n"
                "Response trước không đạt JSON/schema. Chỉ trả đúng MỘT JSON object thuần, "
                "không Markdown, không ```json, không prose bên ngoài. Giữ đúng field schema, "
                "candidate ID và quyết định dựa trên payload gốc.\n"
            )
            repaired_messages = (
                messages[0].model_copy(
                    update={"content": repair_instruction + messages[0].content}
                ),
                *messages[1:],
            )
            return self.repair.complete(repaired_messages, validate)


__all__ = ["REPAIR_PROMPT_VERSION", "RepairingCallJournal"]

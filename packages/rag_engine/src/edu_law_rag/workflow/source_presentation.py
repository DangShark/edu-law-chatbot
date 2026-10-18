"""Lossless, opt-in top-level source ordering; not evidence selection or review."""

import json
from collections.abc import Mapping
from typing import Any


def sources_first(payload: Mapping[str, Any]) -> dict[str, Any]:
    source_keys = ("citedSources", "evidence")
    return {key: payload[key] for key in source_keys if key in payload} | {
        key: value for key, value in payload.items() if key not in source_keys
    }


def serialize_source_payload(
    payload: Mapping[str, Any], *, sources_first_presentation: bool = False,
) -> str:
    presented = sources_first(payload) if sources_first_presentation else payload
    return json.dumps(presented, ensure_ascii=False)

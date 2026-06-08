from __future__ import annotations

import json
import math
import re
from copy import deepcopy
from functools import lru_cache
from typing import Any

from .config import get_settings


CJK_RE = re.compile(r"[\u3400-\u9fff\uf900-\ufaff\u3040-\u30ff\uac00-\ud7af]")


@lru_cache(maxsize=1)
def get_context_config() -> dict[str, Any]:
    path = get_settings().settings_dir / "context.json"
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def estimate_tokens(value: Any) -> int:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    if not text:
        return 0

    config = get_context_config().get("token_estimation", {})
    cjk_chars_per_token = float(config.get("cjk_chars_per_token", 0.7))
    latin_chars_per_token = float(config.get("latin_chars_per_token", 4.0))
    minimum_text_tokens = int(config.get("minimum_text_tokens", 1))

    cjk_count = len(CJK_RE.findall(text))
    latin_count = len(text) - cjk_count
    estimated = math.ceil(
        (cjk_count / max(cjk_chars_per_token, 0.1))
        + (latin_count / max(latin_chars_per_token, 0.1))
    )
    return max(minimum_text_tokens, estimated)


def trim_text_to_tokens(text: str, max_tokens: int, *, keep: str = "tail") -> str:
    if max_tokens <= 0:
        return ""
    if estimate_tokens(text) <= max_tokens:
        return text

    marker = "\n...[context trimmed]...\n"
    marker_tokens = estimate_tokens(marker)
    use_marker = marker_tokens < max_tokens
    available = max(max_tokens - marker_tokens, 1) if use_marker else max_tokens

    low = 0
    high = len(text)
    best = ""
    while low <= high:
        mid = (low + high) // 2
        if mid == 0:
            candidate = ""
        else:
            candidate = text[-mid:] if keep == "tail" else text[:mid]
        if estimate_tokens(candidate) <= available:
            best = candidate
            low = mid + 1
        else:
            high = mid - 1
    if not use_marker:
        return best
    return marker + best if keep == "tail" else best + marker


def trim_json_value(value: Any, max_tokens: int, *, keep: str = "tail") -> Any:
    if isinstance(value, str):
        return trim_text_to_tokens(value, max_tokens, keep=keep)
    return value


def trim_layers_for_context(
    layers: list[dict[str, Any]],
    layer_config: dict[str, Any],
) -> list[dict[str, Any]]:
    per_field_tokens = int(layer_config.get("per_field_tokens", 2500))
    max_tokens_by_layer = layer_config.get("max_tokens_by_layer", {})
    trimmed_layers: list[dict[str, Any]] = []

    for layer in layers:
        layer_copy = deepcopy(layer)
        layer_key = layer_copy.get("key")
        layer_budget = int(max_tokens_by_layer.get(layer_key, per_field_tokens * 4))
        used = estimate_tokens(
            {
                "key": layer_copy.get("key"),
                "name": layer_copy.get("name"),
            }
        )

        trimmed_items = []
        for item in layer_copy.get("items", []):
            item_copy = deepcopy(item)
            item_budget = min(per_field_tokens, max(layer_budget - used, 0))
            if item_copy.get("type") == "text":
                item_copy["value"] = trim_json_value(
                    item_copy.get("value") or "",
                    item_budget,
                    keep="tail",
                )
            item_tokens = estimate_tokens(item_copy)
            if used + item_tokens <= layer_budget or not trimmed_items:
                trimmed_items.append(item_copy)
                used += item_tokens
            else:
                break

        layer_copy["items"] = trimmed_items
        trimmed_layers.append(layer_copy)

    return trimmed_layers


def trim_messages_for_context(
    messages: list[dict[str, Any]],
    message_config: dict[str, Any],
) -> list[dict[str, str]]:
    max_items = int(message_config.get("max_items", 120))
    max_tokens = int(message_config.get("max_tokens", 180000))
    per_message_tokens = int(message_config.get("per_message_tokens", 12000))
    selected = list(messages)[-max_items:]

    trimmed: list[dict[str, str]] = []
    used = 0
    for item in reversed(selected):
        content = trim_text_to_tokens(str(item.get("content") or ""), per_message_tokens, keep="tail")
        role = "assistant" if item.get("role") == "avatar" else "user"
        message = {"role": role, "content": content}
        tokens = estimate_tokens(message)
        if used + tokens > max_tokens and trimmed:
            break
        trimmed.append(message)
        used += tokens

    return list(reversed(trimmed))


def trim_memories_for_context(
    memories: list[dict[str, Any]],
    memory_config: dict[str, Any],
) -> list[dict[str, Any]]:
    max_items = int(memory_config.get("max_items", 80))
    max_tokens = int(memory_config.get("max_tokens", 120000))
    per_entry_tokens = int(memory_config.get("per_entry_tokens", 5000))
    selected = list(memories)[-max_items:]

    trimmed: list[dict[str, Any]] = []
    used = 0
    for memory in reversed(selected):
        memory_copy = deepcopy(memory)
        for key, value in list(memory_copy.items()):
            if isinstance(value, str):
                memory_copy[key] = trim_text_to_tokens(value, per_entry_tokens, keep="tail")
        tokens = estimate_tokens(memory_copy)
        if used + tokens > max_tokens and trimmed:
            break
        trimmed.append(memory_copy)
        used += tokens

    return list(reversed(trimmed))


def fit_messages_to_request_budget(messages: list[dict[str, str]]) -> list[dict[str, str]]:
    config = get_context_config()
    budget = int(config.get("request_context_budget_tokens", 500000)) - int(
        config.get("response_token_reserve", 65536)
    )
    budget = max(budget, 1000)
    if estimate_tokens(messages) <= budget:
        return messages

    system_messages = [m for m in messages if m.get("role") == "system"]
    dialogue = [m for m in messages if m.get("role") != "system"]
    preserved_last = dialogue[-1:] if dialogue else []
    middle = dialogue[:-1]

    kept_middle: list[dict[str, str]] = []
    used = estimate_tokens(system_messages + preserved_last)
    for message in reversed(middle):
        tokens = estimate_tokens(message)
        if used + tokens > budget and kept_middle:
            break
        if used + tokens <= budget:
            kept_middle.append(message)
            used += tokens
    result = system_messages + list(reversed(kept_middle)) + preserved_last

    if estimate_tokens(result) <= budget:
        return result

    compacted = deepcopy(result)
    for message in compacted:
        if message.get("role") == "system":
            message["content"] = trim_text_to_tokens(message.get("content", ""), budget // 2, keep="tail")
    if estimate_tokens(compacted) <= budget:
        return compacted

    final = deepcopy(compacted)
    system_tokens = estimate_tokens([m for m in final if m.get("role") == "system"])
    for message in final:
        if message.get("role") != "system":
            remaining = max(budget - system_tokens - 200, 1)
            message["content"] = trim_text_to_tokens(message.get("content", ""), remaining, keep="tail")
            break
    if estimate_tokens(final) <= budget:
        return final

    for message in final:
        message["content"] = trim_text_to_tokens(
            message.get("content", ""),
            max(budget // max(len(final), 1), 1),
            keep="tail",
        )
    while len(final) > 1 and estimate_tokens(final) > budget:
        final.pop(1)
    if estimate_tokens(final) > budget and final:
        final[0]["content"] = trim_text_to_tokens(final[0].get("content", ""), budget, keep="tail")
    return final

from __future__ import annotations

import json
import re
from string import Template
from typing import Any, Iterator

from .config import get_settings
from .context_manager import (
    fit_messages_to_request_budget,
    get_context_config,
    trim_layers_for_context,
    trim_memories_for_context,
    trim_messages_for_context,
    trim_text_to_tokens,
)
from .db import (
    avatar_conn,
    json_dumps,
    now_iso,
    record_state_event,
    rows_to_dicts,
)
from .llm import DashScopeLLM


def _load_prompt(name: str, values: dict[str, Any]) -> str:
    path = get_settings().settings_dir / name
    template = Template(path.read_text(encoding="utf-8"))
    return template.safe_substitute({k: str(v) for k, v in values.items()})


def _extract_json(text: str) -> dict[str, Any]:
    text = text.strip()
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, flags=re.S)
        if not match:
            raise
        value = json.loads(match.group(0))
    if not isinstance(value, dict):
        raise ValueError("Expected a JSON object")
    return value


def _clamp_number(key: str, value: Any) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        number = 0.0
    if key == "emotional_valence":
        return max(-1.0, min(1.0, number))
    return max(0.0, min(1.0, number))


def get_dimensions() -> list[dict[str, Any]]:
    with avatar_conn() as conn:
        rows = conn.execute(
            """
            SELECT * FROM layer_dimensions
            ORDER BY sort_order ASC
            """
        ).fetchall()
    return rows_to_dicts(rows)


def _state_value(row: dict[str, Any]) -> str | float | None:
    if row["value_type"] == "number":
        return row["value_number"]
    return row["value_text"]


def _group_state(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    layers: dict[str, dict[str, Any]] = {}
    for row in rows:
        layer = layers.setdefault(
            row["layer_key"],
            {
                "key": row["layer_key"],
                "name": row["layer_name"],
                "items": [],
            },
        )
        layer["items"].append(
            {
                "dimension_id": row["dimension_id"],
                "key": row["dimension_key"],
                "name": row["dimension_name"],
                "type": row["value_type"],
                "description": row["description"],
                "value": _state_value(row),
            }
        )
    return list(layers.values())


def list_avatars() -> list[dict[str, Any]]:
    with avatar_conn() as conn:
        rows = conn.execute(
            """
            SELECT id, name, summary, created_at, updated_at
            FROM avatars
            ORDER BY updated_at DESC, id DESC
            """
        ).fetchall()
    return rows_to_dicts(rows)


def get_avatar(avatar_id: int) -> dict[str, Any]:
    with avatar_conn() as conn:
        avatar = conn.execute("SELECT * FROM avatars WHERE id = ?", (avatar_id,)).fetchone()
        if avatar is None:
            raise KeyError(f"Avatar {avatar_id} not found")
        state_rows = conn.execute(
            """
            SELECT
                s.id AS state_id,
                s.avatar_id,
                s.dimension_id,
                s.value_text,
                s.value_number,
                d.layer_key,
                d.layer_name,
                d.dimension_key,
                d.dimension_name,
                d.value_type,
                d.description,
                d.sort_order
            FROM avatar_states s
            JOIN layer_dimensions d ON d.id = s.dimension_id
            WHERE s.avatar_id = ?
            ORDER BY d.sort_order ASC
            """,
            (avatar_id,),
        ).fetchall()
        message_rows = conn.execute(
            """
            SELECT id, role, content, created_at
            FROM messages
            WHERE avatar_id = ?
            ORDER BY id ASC
            LIMIT 200
            """,
            (avatar_id,),
        ).fetchall()
        memory_rows = conn.execute(
            """
            SELECT *
            FROM memory_entries
            WHERE avatar_id = ?
            ORDER BY id DESC
            LIMIT 12
            """,
            (avatar_id,),
        ).fetchall()
    return {
        "avatar": dict(avatar),
        "layers": _group_state(rows_to_dicts(state_rows)),
        "messages": rows_to_dicts(message_rows),
        "memories": list(reversed(rows_to_dicts(memory_rows))),
    }


def get_messages(avatar_id: int, limit: int = 80) -> list[dict[str, Any]]:
    with avatar_conn() as conn:
        rows = conn.execute(
            """
            SELECT id, role, content, created_at
            FROM messages
            WHERE avatar_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (avatar_id, limit),
        ).fetchall()
    return list(reversed(rows_to_dicts(rows)))


def _flat_state(avatar_id: int) -> dict[str, Any]:
    detail = get_avatar(avatar_id)
    flat: dict[str, Any] = {}
    for layer in detail["layers"]:
        for item in layer["items"]:
            flat[item["key"]] = item["value"]
    return flat


def _recent_memories(avatar_id: int, limit: int = 8) -> list[dict[str, Any]]:
    with avatar_conn() as conn:
        rows = conn.execute(
            """
            SELECT
                event_fact,
                subjective_interpretation,
                emotion_delta,
                relationship_delta,
                belief_delta,
                goal_delta,
                unfinished_items,
                behavior_tendency,
                confidence,
                decay_rule,
                created_at
            FROM memory_entries
            WHERE avatar_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (avatar_id, limit),
        ).fetchall()
    return list(reversed(rows_to_dicts(rows)))


def _fallback_profile(description: str) -> dict[str, Any]:
    short = description.strip()[:80] or "一个尚未被完整描述的数字人"
    return {
        "name": "初生数字人",
        "summary": f"基于描述生成的数字人：{short}",
        "states": {
            "speech_tone": "温和、认真，带一点试探性的亲近。",
            "response_style": "先理解对方，再用简洁的话说出自己的想法。",
            "inner_monologue": f"我正在根据这段描述形成自己：{short}",
            "core_values": "重视真实、边界、理解和连续性。",
            "active_goals": "通过对话慢慢形成稳定的人格轮廓。",
        },
    }


def _llm_profile(description: str, dimensions: list[dict[str, Any]]) -> dict[str, Any]:
    context_config = get_context_config().get("create_avatar", {})
    description = trim_text_to_tokens(
        description,
        int(context_config.get("description_max_tokens", 12000)),
        keep="head",
    )
    dimensions_json = json_dumps(
        [
            {
                "key": d["dimension_key"],
                "name": d["dimension_name"],
                "type": d["value_type"],
                "description": d["description"],
            }
            for d in dimensions
        ]
    )
    dimensions_json = trim_text_to_tokens(
        dimensions_json,
        int(context_config.get("dimensions_max_tokens", 40000)),
        keep="head",
    )
    prompt = _load_prompt(
        "create_avatar.txt",
        {
            "description": description,
            "dimensions_json": dimensions_json,
        },
    )
    llm = DashScopeLLM()
    text = llm.complete(
        purpose="create_avatar",
        json_mode=True,
        temperature=0.55,
        messages=fit_messages_to_request_budget(
            [
                {"role": "system", "content": "你是数字人人格建模助手，只输出合法 JSON。"},
                {"role": "user", "content": prompt},
            ]
        ),
    )
    return _extract_json(text)


def create_avatar(description: str) -> dict[str, Any]:
    description = description.strip()
    if not description:
        raise ValueError("Description is required")

    dimensions = get_dimensions()
    try:
        profile = _llm_profile(description, dimensions)
    except Exception:
        profile = _fallback_profile(description)

    states = profile.get("states") if isinstance(profile.get("states"), dict) else {}
    name = str(profile.get("name") or "新数字人").strip()[:80]
    summary = str(profile.get("summary") or description[:160]).strip()

    created = now_iso()
    with avatar_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO avatars (name, summary, source_description, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (name, summary, description, created, created),
        )
        avatar_id = int(cur.lastrowid)
        for dimension in dimensions:
            key = dimension["dimension_key"]
            raw_value = states.get(key)
            if dimension["value_type"] == "number":
                value_number = (
                    _clamp_number(key, raw_value)
                    if raw_value is not None
                    else dimension["default_number"]
                )
                value_text = None
            else:
                value_number = None
                value_text = (
                    str(raw_value).strip()
                    if raw_value is not None and str(raw_value).strip()
                    else dimension["default_text"]
                )
            conn.execute(
                """
                INSERT INTO avatar_states (
                    avatar_id, dimension_id, value_text, value_number, updated_at
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (avatar_id, dimension["id"], value_text, value_number, created),
            )
    return get_avatar(avatar_id)


def add_message(avatar_id: int, role: str, content: str) -> int:
    created = now_iso()
    with avatar_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO messages (avatar_id, role, content, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (avatar_id, role, content, created),
        )
        conn.execute(
            "UPDATE avatars SET updated_at = ? WHERE id = ?",
            (created, avatar_id),
        )
        return int(cur.lastrowid)


def _chat_prompt(avatar_id: int, user_message: str) -> list[dict[str, str]]:
    detail = get_avatar(avatar_id)
    avatar = detail["avatar"]
    context_config = get_context_config().get("chat", {})
    message_config = context_config.get("message_history", {})
    memory_config = context_config.get("memory_entries", {})
    layer_config = context_config.get("layers", {})
    recent = get_messages(avatar_id, limit=int(message_config.get("max_items", 120)))
    context_layers = trim_layers_for_context(detail["layers"], layer_config)
    context_memories = trim_memories_for_context(
        _recent_memories(avatar_id, limit=int(memory_config.get("max_items", 80))),
        memory_config,
    )
    system_prompt = _load_prompt(
        "chat.txt",
        {
            "avatar_name": avatar["name"],
            "avatar_summary": avatar["summary"],
            "source_description": avatar["source_description"],
            "layers_json": json_dumps(context_layers),
            "memories_json": json_dumps(context_memories),
        },
    )
    messages: list[dict[str, str]] = [{"role": "system", "content": system_prompt}]
    messages.extend(trim_messages_for_context(recent, message_config))
    if not recent or recent[-1]["content"] != user_message:
        messages.append({"role": "user", "content": user_message})
    return fit_messages_to_request_budget(messages)


def _fallback_reply(user_message: str, avatar: dict[str, Any]) -> str:
    name = avatar["avatar"]["name"]
    if "你好" in user_message or "hi" in user_message.lower():
        return f"你好，我是{name}。我会慢慢把自己说清楚，也会记住我们之间的变化。"
    return (
        "我听见你说的了。现在我一边回应你，一边也在调整自己对这段关系的判断："
        "哪些地方可以靠近，哪些地方需要保留边界。你可以继续试着影响我。"
    )


def _update_state_with_llm(
    *,
    avatar_id: int,
    user_message: str,
    assistant_reply: str,
    assistant_message_id: int,
) -> dict[str, Any]:
    before = _flat_state(avatar_id)
    detail = get_avatar(avatar_id)
    context_config = get_context_config().get("state_update", {})
    context_layers = trim_layers_for_context(detail["layers"], context_config.get("layers", {}))
    context_user_message = trim_text_to_tokens(
        user_message,
        int(context_config.get("user_message_max_tokens", 12000)),
        keep="tail",
    )
    context_assistant_reply = trim_text_to_tokens(
        assistant_reply,
        int(context_config.get("assistant_reply_max_tokens", 30000)),
        keep="tail",
    )
    prompt = _load_prompt(
        "update_state.txt",
        {
            "layers_json": json_dumps(context_layers),
            "user_message": context_user_message,
            "assistant_reply": context_assistant_reply,
        },
    )
    llm = DashScopeLLM()
    text = llm.complete(
        purpose="update_state",
        json_mode=True,
        temperature=0.35,
        messages=fit_messages_to_request_budget(
            [
                {"role": "system", "content": "你是数字人状态更新器，只输出合法 JSON。"},
                {"role": "user", "content": prompt},
            ]
        ),
    )
    result = _extract_json(text)
    changes = result.get("states") if isinstance(result.get("states"), dict) else {}
    notes = str(result.get("notes") or "").strip() or None
    _apply_state_changes(avatar_id, changes)
    _record_memory_entry(
        avatar_id=avatar_id,
        trigger_message_id=assistant_message_id,
        memory=result.get("memory_entry"),
        fallback={
            "event_fact": "用户和数字人完成了一轮新的对话。",
            "subjective_interpretation": notes or "这轮对话提供了新的关系信号。",
            "emotion_delta": "情绪状态按本轮对话小幅更新。",
            "relationship_delta": "关系亲近和安全感根据用户表达微调。",
            "belief_delta": "对用户意图的判断获得一点新证据。",
            "goal_delta": "继续维持可对话、可变化的关系。",
            "unfinished_items": "观察用户后续是否延续同样的互动方式。",
            "behavior_tendency": "下次回应会参考本轮形成的靠近或防御倾向。",
            "confidence": 0.55,
            "decay_rule": "若后续没有相似信号，这次影响会逐渐减弱。",
        },
    )
    after = _flat_state(avatar_id)
    record_state_event(
        avatar_id=avatar_id,
        trigger_message_id=assistant_message_id,
        event_type="llm_update",
        before=before,
        after=after,
        notes=notes,
    )
    return get_avatar(avatar_id)


def _fallback_update_state(
    *,
    avatar_id: int,
    user_message: str,
    assistant_message_id: int,
) -> dict[str, Any]:
    before = _flat_state(avatar_id)
    changes: dict[str, Any] = {
        "inner_monologue": "我正在把这轮对话当作一次新的关系信号来理解。",
        "user_interpretation": "对方愿意继续互动，说明这段关系还有可探索空间。",
    }
    positive_words = ["喜欢", "谢谢", "理解", "不错", "很好", "靠近"]
    negative_words = ["不对", "讨厌", "失望", "攻击", "无聊", "错"]
    if any(word in user_message for word in positive_words):
        changes.update(
            {
                "emotional_valence": 0.45,
                "safety_appraisal": 0.68,
                "closeness_appraisal": 0.55,
                "respect_appraisal": "感到对方释放了善意，因此更愿意靠近一点。",
            }
        )
    elif any(word in user_message for word in negative_words):
        changes.update(
            {
                "emotional_valence": -0.25,
                "safety_appraisal": 0.38,
                "closeness_appraisal": 0.25,
                "respect_appraisal": "感到需要重新判断对方是否在认真理解我。",
            }
        )
    else:
        changes.update(
            {
                "emotional_valence": 0.12,
                "emotional_arousal": 0.36,
                "closeness_appraisal": 0.42,
            }
        )
    _apply_state_changes(avatar_id, changes)
    _record_memory_entry(
        avatar_id=avatar_id,
        trigger_message_id=assistant_message_id,
        memory=None,
        fallback={
            "event_fact": "用户发送了一条新消息，数字人给出了一次规则兜底回复。",
            "subjective_interpretation": "这轮对话被视为关系探索信号，而不是长期结论。",
            "emotion_delta": "情绪轻微调整。",
            "relationship_delta": "关系判断小幅变化。",
            "belief_delta": "暂时增加一条低置信度判断。",
            "goal_delta": "保持对话连续性。",
            "unfinished_items": "等待下一轮更明确的互动信号。",
            "behavior_tendency": "继续温和回应，并观察用户意图。",
            "confidence": 0.35,
            "decay_rule": "若没有再次出现类似信号，很快衰减。",
        },
    )
    after = _flat_state(avatar_id)
    record_state_event(
        avatar_id=avatar_id,
        trigger_message_id=assistant_message_id,
        event_type="fallback_update",
        before=before,
        after=after,
        notes="LLM state update failed or was unavailable; fallback rules were used.",
    )
    return get_avatar(avatar_id)


def _apply_state_changes(avatar_id: int, changes: dict[str, Any]) -> None:
    if not changes:
        return
    with avatar_conn() as conn:
        dimensions = {
            row["dimension_key"]: dict(row)
            for row in conn.execute("SELECT * FROM layer_dimensions").fetchall()
        }
        timestamp = now_iso()
        for key, raw_value in changes.items():
            dimension = dimensions.get(key)
            if not dimension:
                continue
            if dimension["value_type"] == "number":
                target_number = _clamp_number(key, raw_value)
                current = conn.execute(
                    """
                    SELECT value_number
                    FROM avatar_states
                    WHERE avatar_id = ? AND dimension_id = ?
                    """,
                    (avatar_id, dimension["id"]),
                ).fetchone()
                if current is not None and current["value_number"] is not None:
                    previous = float(current["value_number"])
                    max_delta = 0.35 if key == "emotional_valence" else 0.25
                    delta = max(-max_delta, min(max_delta, target_number - previous))
                    value_number = previous + delta
                else:
                    value_number = target_number
                value_text = None
            else:
                value_number = None
                value_text = str(raw_value).strip()[:1200]
            conn.execute(
                """
                UPDATE avatar_states
                SET value_text = ?, value_number = ?, updated_at = ?
                WHERE avatar_id = ? AND dimension_id = ?
                """,
                (value_text, value_number, timestamp, avatar_id, dimension["id"]),
            )
        conn.execute(
            "UPDATE avatars SET updated_at = ? WHERE id = ?",
            (timestamp, avatar_id),
        )


def _record_memory_entry(
    *,
    avatar_id: int,
    trigger_message_id: int,
    memory: Any,
    fallback: dict[str, Any],
) -> None:
    if not isinstance(memory, dict):
        memory = fallback
    fields = {
        "event_fact": str(memory.get("event_fact") or fallback["event_fact"]).strip(),
        "subjective_interpretation": str(
            memory.get("subjective_interpretation") or fallback["subjective_interpretation"]
        ).strip(),
        "emotion_delta": str(memory.get("emotion_delta") or fallback["emotion_delta"]).strip(),
        "relationship_delta": str(
            memory.get("relationship_delta") or fallback["relationship_delta"]
        ).strip(),
        "belief_delta": str(memory.get("belief_delta") or fallback["belief_delta"]).strip(),
        "goal_delta": str(memory.get("goal_delta") or fallback["goal_delta"]).strip(),
        "unfinished_items": str(
            memory.get("unfinished_items") or fallback["unfinished_items"]
        ).strip(),
        "behavior_tendency": str(
            memory.get("behavior_tendency") or fallback["behavior_tendency"]
        ).strip(),
        "confidence": _clamp_number("confidence", memory.get("confidence", fallback["confidence"])),
        "decay_rule": str(memory.get("decay_rule") or fallback["decay_rule"]).strip(),
    }
    with avatar_conn() as conn:
        conn.execute(
            """
            INSERT INTO memory_entries (
                avatar_id, trigger_message_id, event_fact,
                subjective_interpretation, emotion_delta, relationship_delta,
                belief_delta, goal_delta, unfinished_items, behavior_tendency,
                confidence, decay_rule, created_at
            )
            VALUES (
                :avatar_id, :trigger_message_id, :event_fact,
                :subjective_interpretation, :emotion_delta, :relationship_delta,
                :belief_delta, :goal_delta, :unfinished_items, :behavior_tendency,
                :confidence, :decay_rule, :created_at
            )
            """,
            {
                **fields,
                "avatar_id": avatar_id,
                "trigger_message_id": trigger_message_id,
                "created_at": now_iso(),
            },
        )


def sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def chat_stream(avatar_id: int, user_message: str) -> Iterator[str]:
    user_message = user_message.strip()
    if not user_message:
        yield sse("error", {"message": "消息不能为空"})
        return

    try:
        detail = get_avatar(avatar_id)
    except KeyError:
        yield sse("error", {"message": "数字人不存在"})
        return

    add_message(avatar_id, "user", user_message)
    messages = _chat_prompt(avatar_id, user_message)
    llm = DashScopeLLM()
    chunks: list[str] = []
    try:
        for token in llm.stream(purpose="chat", messages=messages):
            chunks.append(token)
            yield sse("token", {"content": token})
        assistant_reply = "".join(chunks).strip()
    except Exception:
        assistant_reply = _fallback_reply(user_message, detail)
        for token in re.findall(r".{1,8}", assistant_reply, flags=re.S):
            yield sse("token", {"content": token})

    if not assistant_reply:
        assistant_reply = "我刚才沉默了一下。请再说一遍，我会重新接住这个话题。"
        yield sse("token", {"content": assistant_reply})

    assistant_message_id = add_message(avatar_id, "avatar", assistant_reply)
    try:
        updated = _update_state_with_llm(
            avatar_id=avatar_id,
            user_message=user_message,
            assistant_reply=assistant_reply,
            assistant_message_id=assistant_message_id,
        )
    except Exception:
        updated = _fallback_update_state(
            avatar_id=avatar_id,
            user_message=user_message,
            assistant_message_id=assistant_message_id,
        )
    yield sse(
        "state",
        {
            "layers": updated["layers"],
            "avatar": updated["avatar"],
            "memories": updated.get("memories", []),
        },
    )
    yield sse("done", {"message": "ok"})

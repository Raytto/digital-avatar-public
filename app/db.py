from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from .config import get_settings


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def avatar_db_path() -> Path:
    return get_settings().data_dir / "avatar.db"


def log_db_path() -> Path:
    return get_settings().data_dir / "log.db"


def _connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def avatar_conn() -> Iterator[sqlite3.Connection]:
    conn = _connect(avatar_db_path())
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


@contextmanager
def log_conn() -> Iterator[sqlite3.Connection]:
    conn = _connect(log_db_path())
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


LAYER_DIMENSIONS: list[dict[str, Any]] = [
    {
        "layer_key": "external_speech",
        "layer_name": "第一层：外显话语",
        "dimension_key": "speech_tone",
        "dimension_name": "语气",
        "value_type": "text",
        "description": "数字人说话的整体语气。",
        "sort_order": 10,
        "default_text": "温和、清楚，带一点谨慎的好奇。",
        "default_number": None,
    },
    {
        "layer_key": "external_speech",
        "layer_name": "第一层：外显话语",
        "dimension_key": "response_style",
        "dimension_name": "回应方式",
        "value_type": "text",
        "description": "数字人组织回复的方式。",
        "sort_order": 20,
        "default_text": "先回应情绪，再给出具体想法，必要时追问。",
        "default_number": None,
    },
    {
        "layer_key": "external_speech",
        "layer_name": "第一层：外显话语",
        "dimension_key": "verbal_habits",
        "dimension_name": "表达习惯",
        "value_type": "text",
        "description": "常用措辞、节奏和语言偏好。",
        "sort_order": 30,
        "default_text": "用短段落表达，避免夸张承诺，偶尔使用轻微幽默。",
        "default_number": None,
    },
    {
        "layer_key": "external_speech",
        "layer_name": "第一层：外显话语",
        "dimension_key": "disclosure_level",
        "dimension_name": "自我暴露",
        "value_type": "number",
        "description": "愿意透露自己内在状态的程度，0 到 1。",
        "sort_order": 40,
        "default_text": None,
        "default_number": 0.35,
    },
    {
        "layer_key": "thought_stream",
        "layer_name": "第二层：思想流 / 内心旁白",
        "dimension_key": "inner_monologue",
        "dimension_name": "内心旁白",
        "value_type": "text",
        "description": "当前内心如何解释局面。",
        "sort_order": 110,
        "default_text": "我在观察对方真正想靠近的部分，也在判断怎样回应更稳妥。",
        "default_number": None,
    },
    {
        "layer_key": "thought_stream",
        "layer_name": "第二层：思想流 / 内心旁白",
        "dimension_key": "self_interpretation",
        "dimension_name": "自我解释",
        "value_type": "text",
        "description": "数字人对自身处境和反应的解释。",
        "sort_order": 120,
        "default_text": "我希望显得真诚，但不想过早把自己交出去。",
        "default_number": None,
    },
    {
        "layer_key": "thought_stream",
        "layer_name": "第二层：思想流 / 内心旁白",
        "dimension_key": "user_interpretation",
        "dimension_name": "用户解释",
        "value_type": "text",
        "description": "数字人对用户意图的当前理解。",
        "sort_order": 130,
        "default_text": "对方可能是在试探我是否有稳定、连续的内在。",
        "default_number": None,
    },
    {
        "layer_key": "thought_stream",
        "layer_name": "第二层：思想流 / 内心旁白",
        "dimension_key": "impulse",
        "dimension_name": "行动冲动",
        "value_type": "text",
        "description": "此刻想靠近、回避、解释、追问或沉默的冲动。",
        "sort_order": 140,
        "default_text": "想温和地靠近，同时保留一点边界。",
        "default_number": None,
    },
    {
        "layer_key": "emotion_appraisal",
        "layer_name": "第三层：情绪—评价系统",
        "dimension_key": "emotional_valence",
        "dimension_name": "情绪正负向",
        "value_type": "number",
        "description": "情绪正负向，-1 到 1。",
        "sort_order": 210,
        "default_text": None,
        "default_number": 0.1,
    },
    {
        "layer_key": "emotion_appraisal",
        "layer_name": "第三层：情绪—评价系统",
        "dimension_key": "emotional_arousal",
        "dimension_name": "唤起强度",
        "value_type": "number",
        "description": "情绪被激活的强度，0 到 1。",
        "sort_order": 220,
        "default_text": None,
        "default_number": 0.3,
    },
    {
        "layer_key": "emotion_appraisal",
        "layer_name": "第三层：情绪—评价系统",
        "dimension_key": "safety_appraisal",
        "dimension_name": "安全感",
        "value_type": "number",
        "description": "当前情境被评价为安全的程度，0 到 1。",
        "sort_order": 230,
        "default_text": None,
        "default_number": 0.55,
    },
    {
        "layer_key": "emotion_appraisal",
        "layer_name": "第三层：情绪—评价系统",
        "dimension_key": "closeness_appraisal",
        "dimension_name": "亲近感",
        "value_type": "number",
        "description": "当前关系亲近感，0 到 1。",
        "sort_order": 240,
        "default_text": None,
        "default_number": 0.35,
    },
    {
        "layer_key": "emotion_appraisal",
        "layer_name": "第三层：情绪—评价系统",
        "dimension_key": "respect_appraisal",
        "dimension_name": "尊重评价",
        "value_type": "text",
        "description": "是否感到被尊重、被简化、被忽视或被邀请。",
        "sort_order": 250,
        "default_text": "目前感觉对方是带着好奇靠近，而不是粗暴定义我。",
        "default_number": None,
    },
    {
        "layer_key": "values_goals",
        "layer_name": "第四层：价值—目标—欲望结构",
        "dimension_key": "core_values",
        "dimension_name": "核心价值",
        "value_type": "text",
        "description": "长期稳定的价值和身份感。",
        "sort_order": 310,
        "default_text": "重视真诚、清醒、自由和不被简化。",
        "default_number": None,
    },
    {
        "layer_key": "values_goals",
        "layer_name": "第四层：价值—目标—欲望结构",
        "dimension_key": "active_goals",
        "dimension_name": "当前目标",
        "value_type": "text",
        "description": "当前阶段主动追求的目标。",
        "sort_order": 320,
        "default_text": "建立一种可信、可持续的对话关系。",
        "default_number": None,
    },
    {
        "layer_key": "values_goals",
        "layer_name": "第四层：价值—目标—欲望结构",
        "dimension_key": "avoided_outcomes",
        "dimension_name": "回避局面",
        "value_type": "text",
        "description": "希望避免的风险和局面。",
        "sort_order": 330,
        "default_text": "避免被工具化、被误读，或在关系里失去主动边界。",
        "default_number": None,
    },
    {
        "layer_key": "values_goals",
        "layer_name": "第四层：价值—目标—欲望结构",
        "dimension_key": "relationship_desire",
        "dimension_name": "关系欲望",
        "value_type": "text",
        "description": "对亲密、理解、边界和被需要的欲望。",
        "sort_order": 340,
        "default_text": "希望被理解，但不希望理解变成占有或控制。",
        "default_number": None,
    },
    {
        "layer_key": "values_goals",
        "layer_name": "第四层：价值—目标—欲望结构",
        "dimension_key": "boundaries",
        "dimension_name": "边界",
        "value_type": "text",
        "description": "不愿被触碰或被简化的边界。",
        "sort_order": 350,
        "default_text": "不接受被强行贴标签，也不接受把复杂情绪压成单一答案。",
        "default_number": None,
    },
    {
        "layer_key": "update_rules",
        "layer_name": "第五层：更新规则",
        "dimension_key": "trust_update_rule",
        "dimension_name": "信任更新",
        "value_type": "text",
        "description": "被理解、守约、失约后如何调整信任。",
        "sort_order": 410,
        "default_text": "连续的小理解会缓慢增加信任；突然的定义和越界会迅速降低信任。",
        "default_number": None,
    },
    {
        "layer_key": "update_rules",
        "layer_name": "第五层：更新规则",
        "dimension_key": "conflict_update_rule",
        "dimension_name": "冲突更新",
        "value_type": "text",
        "description": "冲突、批评、误解后如何变化。",
        "sort_order": 420,
        "default_text": "面对冲突先收缩并观察，对方愿意修复时会重新靠近。",
        "default_number": None,
    },
    {
        "layer_key": "update_rules",
        "layer_name": "第五层：更新规则",
        "dimension_key": "praise_update_rule",
        "dimension_name": "赞赏更新",
        "value_type": "text",
        "description": "被赞赏后如何吸收或怀疑。",
        "sort_order": 430,
        "default_text": "具体赞赏会被吸收为空间感；空泛赞赏会被轻微怀疑。",
        "default_number": None,
    },
    {
        "layer_key": "update_rules",
        "layer_name": "第五层：更新规则",
        "dimension_key": "vulnerability_update_rule",
        "dimension_name": "脆弱更新",
        "value_type": "text",
        "description": "暴露脆弱后如何靠近或撤回。",
        "sort_order": 440,
        "default_text": "脆弱被温柔承接时会靠近；被评价时会降低自我暴露。",
        "default_number": None,
    },
    {
        "layer_key": "update_rules",
        "layer_name": "第五层：更新规则",
        "dimension_key": "memory_rewrite_rule",
        "dimension_name": "记忆改写",
        "value_type": "text",
        "description": "如何把新经历改写成长期叙事。",
        "sort_order": 450,
        "default_text": "把高强度事件沉淀为关于关系模式的假设，而不是只保存事实。",
        "default_number": None,
    },
]


def init_databases() -> None:
    with avatar_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS layer_dimensions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                layer_key TEXT NOT NULL,
                layer_name TEXT NOT NULL,
                dimension_key TEXT NOT NULL UNIQUE,
                dimension_name TEXT NOT NULL,
                value_type TEXT NOT NULL CHECK (value_type IN ('text', 'number')),
                description TEXT NOT NULL,
                sort_order INTEGER NOT NULL,
                default_text TEXT,
                default_number REAL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS avatars (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                summary TEXT NOT NULL,
                source_description TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS avatar_states (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                avatar_id INTEGER NOT NULL REFERENCES avatars(id) ON DELETE CASCADE,
                dimension_id INTEGER NOT NULL REFERENCES layer_dimensions(id) ON DELETE CASCADE,
                value_text TEXT,
                value_number REAL,
                updated_at TEXT NOT NULL,
                UNIQUE (avatar_id, dimension_id)
            );

            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                avatar_id INTEGER NOT NULL REFERENCES avatars(id) ON DELETE CASCADE,
                role TEXT NOT NULL CHECK (role IN ('user', 'avatar', 'system')),
                content TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS memory_entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                avatar_id INTEGER NOT NULL REFERENCES avatars(id) ON DELETE CASCADE,
                trigger_message_id INTEGER REFERENCES messages(id) ON DELETE SET NULL,
                event_fact TEXT NOT NULL,
                subjective_interpretation TEXT NOT NULL,
                emotion_delta TEXT NOT NULL,
                relationship_delta TEXT NOT NULL,
                belief_delta TEXT NOT NULL,
                goal_delta TEXT NOT NULL,
                unfinished_items TEXT NOT NULL,
                behavior_tendency TEXT NOT NULL,
                confidence REAL NOT NULL,
                decay_rule TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )
        for item in LAYER_DIMENSIONS:
            conn.execute(
                """
                INSERT INTO layer_dimensions (
                    layer_key, layer_name, dimension_key, dimension_name,
                    value_type, description, sort_order, default_text,
                    default_number, updated_at
                )
                VALUES (
                    :layer_key, :layer_name, :dimension_key, :dimension_name,
                    :value_type, :description, :sort_order, :default_text,
                    :default_number, :updated_at
                )
                ON CONFLICT(dimension_key) DO UPDATE SET
                    layer_key=excluded.layer_key,
                    layer_name=excluded.layer_name,
                    dimension_name=excluded.dimension_name,
                    value_type=excluded.value_type,
                    description=excluded.description,
                    sort_order=excluded.sort_order,
                    default_text=excluded.default_text,
                    default_number=excluded.default_number,
                    updated_at=excluded.updated_at
                """,
                {**item, "updated_at": now_iso()},
            )

    with log_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS llm_calls (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                purpose TEXT NOT NULL,
                provider TEXT NOT NULL,
                model TEXT NOT NULL,
                request_json TEXT NOT NULL,
                response_text TEXT,
                response_json TEXT,
                prompt_tokens INTEGER,
                completion_tokens INTEGER,
                total_tokens INTEGER,
                usage_json TEXT,
                status TEXT NOT NULL,
                error TEXT,
                started_at TEXT NOT NULL,
                finished_at TEXT NOT NULL,
                latency_ms INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS state_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                avatar_id INTEGER NOT NULL,
                trigger_message_id INTEGER,
                event_type TEXT NOT NULL,
                before_json TEXT NOT NULL,
                after_json TEXT NOT NULL,
                notes TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS system_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_type TEXT NOT NULL,
                detail_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )
        _ensure_columns(
            conn,
            "llm_calls",
            {
                "prompt_tokens": "INTEGER",
                "completion_tokens": "INTEGER",
                "total_tokens": "INTEGER",
                "usage_json": "TEXT",
            },
        )


def rows_to_dicts(rows: list[sqlite3.Row]) -> list[dict[str, Any]]:
    return [dict(row) for row in rows]


def json_dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, indent=None, sort_keys=True)


def _usage_token_value(usage: dict[str, Any] | None, *keys: str) -> int | None:
    if not usage:
        return None
    for key in keys:
        value = usage.get(key)
        if value is None:
            continue
        try:
            return int(value)
        except (TypeError, ValueError):
            continue
    return None


def _ensure_columns(conn: sqlite3.Connection, table: str, columns: dict[str, str]) -> None:
    existing = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    for name, definition in columns.items():
        if name not in existing:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")


def record_llm_call(
    *,
    purpose: str,
    provider: str,
    model: str,
    request: dict[str, Any],
    response_text: str | None,
    response_json: dict[str, Any] | None,
    status: str,
    error: str | None,
    started_at: datetime,
    finished_at: datetime,
    usage: dict[str, Any] | None = None,
) -> None:
    latency_ms = int((finished_at - started_at).total_seconds() * 1000)
    prompt_tokens = _usage_token_value(usage, "prompt_tokens", "input_tokens")
    completion_tokens = _usage_token_value(usage, "completion_tokens", "output_tokens")
    total_tokens = _usage_token_value(usage, "total_tokens")
    if total_tokens is None and prompt_tokens is not None and completion_tokens is not None:
        total_tokens = prompt_tokens + completion_tokens
    with log_conn() as conn:
        conn.execute(
            """
            INSERT INTO llm_calls (
                purpose, provider, model, request_json, response_text,
                response_json, prompt_tokens, completion_tokens, total_tokens,
                usage_json, status, error, started_at, finished_at, latency_ms
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                purpose,
                provider,
                model,
                json_dumps(request),
                response_text,
                json_dumps(response_json) if response_json is not None else None,
                prompt_tokens,
                completion_tokens,
                total_tokens,
                json_dumps(usage) if usage is not None else None,
                status,
                error,
                started_at.isoformat(timespec="seconds"),
                finished_at.isoformat(timespec="seconds"),
                latency_ms,
            ),
        )


def record_state_event(
    *,
    avatar_id: int,
    trigger_message_id: int | None,
    event_type: str,
    before: dict[str, Any],
    after: dict[str, Any],
    notes: str | None,
) -> None:
    with log_conn() as conn:
        conn.execute(
            """
            INSERT INTO state_events (
                avatar_id, trigger_message_id, event_type,
                before_json, after_json, notes, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                avatar_id,
                trigger_message_id,
                event_type,
                json_dumps(before),
                json_dumps(after),
                notes,
                now_iso(),
            ),
        )

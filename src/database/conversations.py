"""Store conversations, messages, citations, and feedback in SQLite."""

from contextlib import closing

from .db import DEFAULT_DB_PATH, connect

CONVERSATION_FIELDS = (
    "id, title, vehicle_version, created_at, last_activity_at, is_archived, is_deleted"
)
MESSAGE_FIELDS = "id, sender, content, created_at, reply_to_message_id, model, latency_ms, error"
VISIBLE_CONVERSATION = "user_id = ? AND is_archived = 0 AND is_deleted = 0"


def create_conversation(user_id, *, title=None, vehicle_version=None, path=DEFAULT_DB_PATH) -> int:
    with closing(connect(path)) as db, db:
        cursor = db.execute(
            "INSERT INTO conversations (user_id, title, vehicle_version) VALUES (?, ?, ?)",
            (user_id, title, vehicle_version),
        )
        return cursor.lastrowid


def list_conversations(user_id, *, path=DEFAULT_DB_PATH) -> list[dict]:
    """List the user's visible chats, newest activity first."""
    with closing(connect(path)) as db:
        rows = db.execute(
            f"""SELECT {CONVERSATION_FIELDS}
                FROM conversations WHERE {VISIBLE_CONVERSATION}
                ORDER BY last_activity_at DESC, id DESC""",
            (user_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def _is_active_admin(db, user_id) -> bool:
    row = db.execute(
        "SELECT 1 FROM users WHERE id = ? AND role = 'admin' AND is_active = 1",
        (user_id,),
    ).fetchone()
    return row is not None


def list_all_conversations(admin_id, *, path=DEFAULT_DB_PATH) -> list[dict] | None:
    """List all chats for an authenticated administrator."""
    with closing(connect(path)) as db:
        db.execute("BEGIN")
        if not _is_active_admin(db, admin_id):
            return None

        rows = db.execute(
            """SELECT c.id, u.email, c.title, c.vehicle_version, c.created_at,
                    c.last_activity_at, c.is_archived, c.is_deleted
                FROM conversations AS c JOIN users AS u ON u.id = c.user_id
                ORDER BY c.last_activity_at DESC, c.id DESC"""
        ).fetchall()
    return [dict(row) for row in rows]


def get_visible_conversation(conversation_id, user_id, *, path=DEFAULT_DB_PATH) -> dict | None:
    with closing(connect(path)) as db:
        row = db.execute(
            f"SELECT {CONVERSATION_FIELDS} FROM conversations WHERE id = ? AND {VISIBLE_CONVERSATION}",
            (conversation_id, user_id),
        ).fetchone()
    return dict(row) if row else None


def update_conversation(
    conversation_id, user_id, *, title=None, is_archived=False, is_deleted=False, path=DEFAULT_DB_PATH
) -> dict | None:
    """Rename, archive, or mark a visible chat as deleted for its owner."""
    with closing(connect(path)) as db, db:
        row = db.execute(
            f"""UPDATE conversations
                SET title = COALESCE(?, title), is_archived = ?, is_deleted = ?
                WHERE id = ? AND {VISIBLE_CONVERSATION}
                RETURNING {CONVERSATION_FIELDS}""",
            (title, int(is_archived), int(is_deleted), conversation_id, user_id),
        ).fetchone()
    return dict(row) if row else None


def get_recent_context(conversation_id, user_id, *, limit=12, path=DEFAULT_DB_PATH) -> list[dict]:
    """Return recent messages in chronological order for generation."""
    with closing(connect(path)) as db:
        rows = db.execute(
            f"""SELECT sender, content, status FROM messages
                WHERE conversation_id = (
                    SELECT id FROM conversations WHERE id = ? AND {VISIBLE_CONVERSATION}
                ) AND error IS NULL
                ORDER BY created_at DESC, id DESC LIMIT ?""",
            (conversation_id, user_id, limit),
        ).fetchall()
    return [dict(row) for row in reversed(rows)]


def save_user_message(conversation_id, user_id, content, *, path=DEFAULT_DB_PATH) -> dict | None:
    """Save the user's message before generating a reply."""
    with closing(connect(path)) as db, db:
        row = db.execute(
            f"""INSERT INTO messages (conversation_id, sender, content)
                SELECT id, 'user', ? FROM conversations
                WHERE id = ? AND {VISIBLE_CONVERSATION}
                RETURNING {MESSAGE_FIELDS}""",
            (content, conversation_id, user_id),
        ).fetchone()
        if row is None:
            return None

        title = " ".join(content.split())[:80]
        db.execute(
            "UPDATE conversations SET title = COALESCE(title, ?) WHERE id = ?",
            (title, conversation_id),
        )

    return dict(row)


def save_assistant_response(
    conversation_id, user_id, user_message_id, content, *,
    sources=(), model=None, latency_ms=None, error=None, status=None, path=DEFAULT_DB_PATH,
) -> dict | None:
    """Save a reply and its citations together for an existing user message."""
    with closing(connect(path)) as db, db:
        row = db.execute(
            f"""INSERT INTO messages (
                    conversation_id, sender, content, reply_to_message_id, model, latency_ms, error, status
                )
                SELECT m.conversation_id, 'assistant', ?, m.id, ?, ?, ?, ?
                FROM messages AS m
                JOIN conversations AS c ON c.id = m.conversation_id
                WHERE m.id = ? AND m.conversation_id = ? AND m.sender = 'user'
                    AND c.user_id = ? AND c.is_archived = 0 AND c.is_deleted = 0
                RETURNING {MESSAGE_FIELDS}""",
            (content, model, latency_ms, error, status, user_message_id, conversation_id, user_id),
        ).fetchone()
        if row is None:
            return None

        assistant_message = dict(row)
        stored_sources = [
            {
                "chunk_id": source["chunk_id"],
                "doc_code": source["doc_code"],
                "document_version": source.get("document_version"),
                "page_start": source.get("page_start"),
                "page_end": source.get("page_end"),
                "excerpt": source.get("excerpt"),
                "score": source.get("score"),
                "position": position,
            }
            for position, source in enumerate(sources, start=1)
        ]
        db.executemany(
            """INSERT INTO sources (
                    message_id, chunk_id, doc_code, document_version, page_start, page_end, excerpt, score, position
                ) VALUES (
                    :message_id, :chunk_id, :doc_code, :document_version, :page_start, :page_end, :excerpt, :score, :position
                )""",
            [dict(source, message_id=assistant_message["id"]) for source in stored_sources],
        )

    assistant_message.update(sources=stored_sources, is_useful=None, comment=None)
    return assistant_message


def get_history(conversation_id, *, user_id, path=DEFAULT_DB_PATH) -> list[dict] | None:
    """Read a visible chat for its owner."""
    with closing(connect(path)) as db:
        db.execute("BEGIN")
        chat = db.execute(
            f"SELECT id FROM conversations WHERE id = ? AND {VISIBLE_CONVERSATION}",
            (conversation_id, user_id),
        ).fetchone()
        if chat is None:
            return None
        return _read_history(db, conversation_id)


def get_admin_history(conversation_id, *, admin_id, path=DEFAULT_DB_PATH) -> list[dict] | None:
    """Read any chat for an authenticated administrator, including deleted chats."""
    with closing(connect(path)) as db:
        db.execute("BEGIN")
        if not _is_active_admin(db, admin_id):
            return None

        chat = db.execute(
            "SELECT id FROM conversations WHERE id = ?",
            (conversation_id,),
        ).fetchone()
        if chat is None:
            return None
        return _read_history(db, conversation_id)


def get_source_chunk(conversation_id, message_id, position, user_id, *, path=DEFAULT_DB_PATH):
    """Find a citation in a visible conversation belonging to the caller."""
    with closing(connect(path)) as db:
        row = db.execute(
            f"""SELECT s.chunk_id FROM sources AS s JOIN messages AS m ON m.id = s.message_id
                WHERE m.conversation_id = (
                    SELECT id FROM conversations WHERE id = ? AND {VISIBLE_CONVERSATION}
                ) AND s.message_id = ? AND s.position = ?""",
            (conversation_id, user_id, message_id, position),
        ).fetchone()
    return row["chunk_id"] if row else None


def _read_history(db, conversation_id) -> list[dict]:
    messages = [
        dict(row) for row in db.execute(
            """SELECT m.id, m.sender, m.content, m.created_at, m.reply_to_message_id,
                    m.model, m.latency_ms, m.error, f.is_useful, f.comment
                FROM messages AS m LEFT JOIN feedback AS f ON f.message_id = m.id
                WHERE m.conversation_id = ? ORDER BY m.created_at, m.id""",
            (conversation_id,),
        )
    ]
    sources_by_message = {}
    for row in db.execute(
        """SELECT s.message_id, s.chunk_id, s.doc_code, s.document_version, s.page_start, s.page_end,
                s.excerpt, s.score, s.position
            FROM sources AS s JOIN messages AS m ON m.id = s.message_id
            WHERE m.conversation_id = ? ORDER BY s.message_id, s.position""",
        (conversation_id,),
    ):
        source = dict(row)
        message_id = source.pop("message_id")
        sources_by_message.setdefault(message_id, []).append(source)

    for message in messages:
        if message["sender"] == "assistant":
            message["sources"] = sources_by_message.get(message["id"], [])
            if message["is_useful"] is not None:
                message["is_useful"] = bool(message["is_useful"])
        else:
            del message["is_useful"], message["comment"]
    return messages


def rate_response(message_id, user_id, is_useful: bool, *, comment=None, path=DEFAULT_DB_PATH) -> bool:
    """Set the rating for an assistant reply in the owner's visible chat."""
    with closing(connect(path)) as db, db:
        row = db.execute(
            """INSERT INTO feedback (message_id, is_useful, comment)
                SELECT m.id, ?, ?
                FROM messages AS m JOIN conversations AS c ON c.id = m.conversation_id
                WHERE m.id = ? AND m.sender = 'assistant' AND c.user_id = ?
                    AND c.is_archived = 0 AND c.is_deleted = 0
                ON CONFLICT (message_id) DO UPDATE SET
                    is_useful = excluded.is_useful,
                    comment = excluded.comment,
                    updated_at = excluded.updated_at
                RETURNING id""",
            (int(is_useful), comment, message_id, user_id),
        ).fetchone()
    return row is not None

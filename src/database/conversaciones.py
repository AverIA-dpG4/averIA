"""Chats: conversaciones, mensajes, fuentes citadas y valoraciones.

Estas funciones no comprueban de quién es cada conversación: quien las llame (el backend)
debe verificar antes que pertenece al usuario de la sesión (REQ-24).
"""
from contextlib import closing

from .db import RUTA, conectar


def crear_conversacion(usuario_id, version_sistema=None, titulo=None, subsistema=None, ruta=RUTA) -> int:
    with closing(conectar(ruta)) as db, db:
        cursor = db.execute(
            "INSERT INTO conversacion (usuario_id, version_sistema, titulo, subsistema) VALUES (?, ?, ?, ?)",
            (usuario_id, version_sistema, titulo, subsistema),
        )
        return cursor.lastrowid


def listar_conversaciones(usuario_id, ruta=RUTA) -> list[dict]:
    """Chats visibles del usuario, el de actividad más reciente primero."""
    with closing(conectar(ruta)) as db:
        filas = db.execute(
            """SELECT id, titulo, version_sistema, subsistema, creada_en, actualizada_en
               FROM conversacion
               WHERE usuario_id = ? AND archivada = 0 AND borrado = 0
               ORDER BY actualizada_en DESC, id DESC""",
            (usuario_id,),
        ).fetchall()
    return [dict(f) for f in filas]


def listar_todas_las_conversaciones(ruta=RUTA) -> list[dict]:
    """Para el administrador (FR-8, FR-14): las de todos los usuarios, incluidas archivadas y borradas.

    Quien la llame debe comprobar antes que el usuario de la sesión tiene rol 'admin'.
    """
    with closing(conectar(ruta)) as db:
        filas = db.execute(
            """SELECT c.id, u.email, c.titulo, c.version_sistema, c.subsistema,
                      c.creada_en, c.actualizada_en, c.archivada, c.borrado
               FROM conversacion c JOIN usuario u ON u.id = c.usuario_id
               ORDER BY c.actualizada_en DESC, c.id DESC"""
        ).fetchall()
    return [dict(f) for f in filas]


def guardar_pregunta(conversacion_id, texto, ruta=RUTA) -> int:
    with closing(conectar(ruta)) as db, db:
        cursor = db.execute(
            "INSERT INTO mensaje (conversacion_id, rol, contenido) VALUES (?, 'usuario', ?)",
            (conversacion_id, texto),
        )
        return cursor.lastrowid


def guardar_respuesta(conversacion_id, texto, fuentes, modelo, latencia_ms, error=None, ruta=RUTA) -> int:
    """Guarda la respuesta y sus fuentes en una sola transacción: o se guarda todo o nada.

    `fuentes` es la lista de chunks usados, ordenada por relevancia. Cada uno es un dict con
    `chunk_id` y `doc_code` obligatorios, y `pagina` y `score` opcionales.
    """
    with closing(conectar(ruta)) as db, db:
        cursor = db.execute(
            """INSERT INTO mensaje (conversacion_id, rol, contenido, modelo, latencia_ms, error)
               VALUES (?, 'asistente', ?, ?, ?, ?)""",
            (conversacion_id, texto, modelo, latencia_ms, error),
        )
        mensaje_id = cursor.lastrowid
        db.executemany(
            "INSERT INTO fuente (mensaje_id, chunk_id, doc_code, pagina, score, orden) VALUES (?, ?, ?, ?, ?, ?)",
            [
                (mensaje_id, f["chunk_id"], f["doc_code"], f.get("pagina"), f.get("score"), orden)
                for orden, f in enumerate(fuentes, start=1)
            ],
        )
        return mensaje_id


def historial(conversacion_id, ruta=RUTA) -> list[dict]:
    """Mensajes en orden; las respuestas incluyen sus fuentes en `fuentes`."""
    with closing(conectar(ruta)) as db:
        mensajes = [
            dict(m)
            for m in db.execute(
                """SELECT id, rol, contenido, creado_en, modelo, latencia_ms, error
                   FROM mensaje WHERE conversacion_id = ? ORDER BY creado_en, id""",
                (conversacion_id,),
            )
        ]
        fuentes = {}
        for f in db.execute(
            """SELECT f.mensaje_id, f.chunk_id, f.doc_code, f.pagina, f.score
               FROM fuente f JOIN mensaje m ON m.id = f.mensaje_id
               WHERE m.conversacion_id = ? ORDER BY f.mensaje_id, f.orden""",
            (conversacion_id,),
        ):
            fuentes.setdefault(f["mensaje_id"], []).append({k: f[k] for k in ("chunk_id", "doc_code", "pagina", "score")})
    for m in mensajes:
        if m["rol"] == "asistente":
            m["fuentes"] = fuentes.get(m["id"], [])
    return mensajes


def archivar_conversacion(conversacion_id, ruta=RUTA) -> None:
    with closing(conectar(ruta)) as db, db:
        db.execute("UPDATE conversacion SET archivada = 1 WHERE id = ?", (conversacion_id,))


def borrar_conversacion(conversacion_id, ruta=RUTA) -> None:
    """Borrado lógico (REQ-17): el usuario deja de verla, pero sus mensajes se conservan."""
    with closing(conectar(ruta)) as db, db:
        db.execute("UPDATE conversacion SET borrado = 1 WHERE id = ?", (conversacion_id,))


def valorar_respuesta(mensaje_id, util, comentario=None, ruta=RUTA) -> None:
    """Guarda o cambia la valoración de una respuesta (solo respuestas del asistente)."""
    with closing(conectar(ruta)) as db, db:
        db.execute(
            """INSERT INTO feedback (mensaje_id, util, comentario) VALUES (?, ?, ?)
               ON CONFLICT (mensaje_id) DO UPDATE SET
                   util = excluded.util, comentario = excluded.comentario, creado_en = excluded.creado_en""",
            (mensaje_id, int(bool(util)), comentario),
        )

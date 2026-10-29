-- Base de datos de la aplicación: usuarios, sesiones y conversaciones.
-- Los manuales (chunks y embeddings) no van aquí, sino en Qdrant; `fuente` solo guarda referencias.
-- Fechas en texto ISO-8601 UTC. Requiere `PRAGMA foreign_keys = ON` en cada conexión.

CREATE TABLE IF NOT EXISTS usuario (
    id              INTEGER PRIMARY KEY,
    email           TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    nombre          TEXT    NOT NULL,
    password_hash   TEXT    NOT NULL,
    rol             TEXT    NOT NULL DEFAULT 'tecnico' CHECK (rol IN ('tecnico', 'operario', 'admin')),
    activo          INTEGER NOT NULL DEFAULT 1 CHECK (activo IN (0, 1)),
    creado_en       TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    ultimo_acceso   TEXT
);

CREATE TABLE IF NOT EXISTS sesion (
    id              INTEGER PRIMARY KEY,
    usuario_id      INTEGER NOT NULL REFERENCES usuario(id) ON DELETE CASCADE,
    token_hash      TEXT    NOT NULL UNIQUE,
    creada_en       TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    expira_en       TEXT    NOT NULL,
    revocada        INTEGER NOT NULL DEFAULT 0 CHECK (revocada IN (0, 1))
);

CREATE TABLE IF NOT EXISTS conversacion (
    id              INTEGER PRIMARY KEY,
    usuario_id      INTEGER NOT NULL REFERENCES usuario(id) ON DELETE CASCADE,
    titulo          TEXT,
    -- Versión del ThermoDrive del vehículo; filtra la búsqueda en Qdrant. NULL = sin especificar.
    version_sistema TEXT    CHECK (version_sistema IN ('V1.0', 'V1.1', 'V2.0')),
    creada_en       TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    actualizada_en  TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    archivada       INTEGER NOT NULL DEFAULT 0 CHECK (archivada IN (0, 1)),
    -- REQ-17: los chats no se borran de verdad para conservar el registro de auditoría.
    borrado         INTEGER NOT NULL DEFAULT 0 CHECK (borrado IN (0, 1))
);

CREATE TABLE IF NOT EXISTS mensaje (
    id              INTEGER PRIMARY KEY,
    conversacion_id INTEGER NOT NULL REFERENCES conversacion(id) ON DELETE CASCADE,
    rol             TEXT    NOT NULL CHECK (rol IN ('usuario', 'asistente')),
    contenido       TEXT    NOT NULL,
    creado_en       TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    modelo          TEXT,
    latencia_ms     INTEGER CHECK (latencia_ms >= 0),
    error           TEXT,
    -- Los datos de generación solo tienen sentido en las respuestas del asistente.
    CHECK (rol = 'asistente' OR (modelo IS NULL AND latencia_ms IS NULL AND error IS NULL))
);

-- Chunks citados en cada respuesta. Se copian doc_code y pagina para no perder la
-- trazabilidad si se reindexan los manuales y cambian los chunk_id.
CREATE TABLE IF NOT EXISTS fuente (
    id              INTEGER PRIMARY KEY,
    mensaje_id      INTEGER NOT NULL REFERENCES mensaje(id) ON DELETE CASCADE,
    chunk_id        TEXT    NOT NULL,
    doc_code        TEXT    NOT NULL,
    pagina          INTEGER CHECK (pagina >= 1),
    score           REAL,
    orden           INTEGER NOT NULL CHECK (orden >= 1),
    UNIQUE (mensaje_id, orden)
);

CREATE TABLE IF NOT EXISTS feedback (
    id              INTEGER PRIMARY KEY,
    mensaje_id      INTEGER NOT NULL UNIQUE REFERENCES mensaje(id) ON DELETE CASCADE,
    util            INTEGER NOT NULL CHECK (util IN (0, 1)),
    comentario      TEXT,
    creado_en       TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE INDEX IF NOT EXISTS idx_sesion_usuario        ON sesion(usuario_id);
CREATE INDEX IF NOT EXISTS idx_conversacion_usuario  ON conversacion(usuario_id, actualizada_en);
CREATE INDEX IF NOT EXISTS idx_mensaje_conversacion  ON mensaje(conversacion_id, creado_en);
CREATE INDEX IF NOT EXISTS idx_fuente_mensaje        ON fuente(mensaje_id);

-- SQLite no permite CHECK entre tablas: las fuentes y el feedback solo se asocian a respuestas.
CREATE TRIGGER IF NOT EXISTS fuente_solo_asistente
BEFORE INSERT ON fuente
WHEN (SELECT rol FROM mensaje WHERE id = NEW.mensaje_id) = 'usuario'
BEGIN
    SELECT RAISE(ABORT, 'las fuentes solo se asocian a mensajes del asistente');
END;

CREATE TRIGGER IF NOT EXISTS feedback_solo_asistente
BEFORE INSERT ON feedback
WHEN (SELECT rol FROM mensaje WHERE id = NEW.mensaje_id) = 'usuario'
BEGIN
    SELECT RAISE(ABORT, 'el feedback solo se asocia a mensajes del asistente');
END;

-- Mantiene actualizada_en para ordenar el listado de chats por actividad.
CREATE TRIGGER IF NOT EXISTS conversacion_actividad
AFTER INSERT ON mensaje
BEGIN
    UPDATE conversacion SET actualizada_en = NEW.creado_en WHERE id = NEW.conversacion_id;
END;

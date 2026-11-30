"""Conexión y esquema de la base de datos SQLite.

La usan a la vez la API y el bot (cada uno en su proceso), por eso va en modo WAL.
"""
import json
import os
import sqlite3
from pathlib import Path

RUTA_POR_DEFECTO = Path(__file__).resolve().parent.parent / "data" / "planning.db"

ESQUEMA = """
CREATE TABLE IF NOT EXISTS temas (
    id              INTEGER PRIMARY KEY,
    orden           INTEGER NOT NULL,
    bloque          INTEGER NOT NULL CHECK (bloque BETWEEN 1 AND 4),
    numero          INTEGER NOT NULL,
    titulo          TEXT    NOT NULL,
    estudiado_fecha TEXT
);

-- Solo se guarda el repaso pendiente de cada tema y los ya hechos.
-- El siguiente se crea al marcar el anterior, contando desde el día en que se hizo.
CREATE TABLE IF NOT EXISTS repasos (
    id             INTEGER PRIMARY KEY,
    tema_id        INTEGER NOT NULL REFERENCES temas(id) ON DELETE CASCADE,
    n              INTEGER NOT NULL,
    fecha_prevista TEXT    NOT NULL,
    hecho_fecha    TEXT,
    UNIQUE (tema_id, n)
);

-- tipo = 'tarea'    : algo puntual para un día (se pospone sola si no se hace)
--        'objetivo' : cantidad total con fecha límite (horas de un trabajo de la uni)
--        'habito'   : se repite los días de la semana indicados (ejercicio diario de física)
--        'evento'   : algo con fecha y hora (quedadas, citas, planes de Alicia)
CREATE TABLE IF NOT EXISTS tareas (
    id               INTEGER PRIMARY KEY,
    tipo             TEXT    NOT NULL CHECK (tipo IN ('tarea', 'objetivo', 'habito', 'evento')),
    titulo           TEXT    NOT NULL,
    categoria        TEXT    NOT NULL DEFAULT 'personal',
    fecha            TEXT,
    hora_inicio      TEXT,
    hora_fin         TEXT,
    fecha_limite     TEXT,
    duracion_min     INTEGER,
    total            INTEGER,
    unidad           TEXT,
    min_por_unidad   INTEGER,
    dias_semana      TEXT,     -- hábitos: lista JSON de días, 0 = lunes ... 6 = domingo
    prioridad        INTEGER NOT NULL DEFAULT 2 CHECK (prioridad BETWEEN 1 AND 3),
    importante       INTEGER NOT NULL DEFAULT 0,
    ocupa            INTEGER NOT NULL DEFAULT 1,
    notas            TEXT,
    hecha_fecha      TEXT,
    veces_pospuesta  INTEGER NOT NULL DEFAULT 0,
    recordado        INTEGER NOT NULL DEFAULT 0,
    creada           TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS progreso (
    id        INTEGER PRIMARY KEY,
    tarea_id  INTEGER NOT NULL REFERENCES tareas(id) ON DELETE CASCADE,
    fecha     TEXT    NOT NULL,
    cantidad  INTEGER NOT NULL
);

-- Ajustes de un día concreto: con qué empezar y, como excepción, cuántos repasos como máximo.
CREATE TABLE IF NOT EXISTS dias (
    fecha        TEXT PRIMARY KEY,
    empezar_con  TEXT,
    max_repasos  INTEGER
);

CREATE TABLE IF NOT EXISTS config (
    clave  TEXT PRIMARY KEY,
    valor  TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_tareas_fecha ON tareas (fecha);
CREATE INDEX IF NOT EXISTS idx_repasos_pend ON repasos (hecho_fecha, fecha_prevista);
CREATE INDEX IF NOT EXISTS idx_progreso ON progreso (tarea_id, fecha);
"""

CONFIG_POR_DEFECTO = {
    "fecha_objetivo_temario": "2027-01-15",
    # Hora de levantarse y de acostarse: fuera de esta franja es "Dormir"
    "jornada": {
        "laborable": {"inicio": "09:00", "fin": "00:00"},
        "finde": {"inicio": "09:00", "fin": "00:00"},
    },
    # dias: 0 = lunes ... 6 = domingo
    "bloques_fijos": [
        {"nombre": "Comida", "tipo": "comida", "inicio": "14:30", "fin": "16:00", "dias": [0, 1, 2, 3, 4, 5, 6]},
        {"nombre": "Cena", "tipo": "comida", "inicio": "21:30", "fin": "22:30", "dias": [0, 1, 2, 3, 4, 5, 6]},
        {"nombre": "Ocio", "tipo": "ocio", "inicio": "22:30", "fin": "00:00", "dias": [0, 1, 2, 3, 4, 5, 6]},
    ],
    "min_tema_nuevo": 120,
    "min_repaso": 60,
    "min_pausa": 10,
    "min_ocio": 120,   # mínimo de ocio/hobby al día; si los bloques fijos no llegan, la rutina reserva más
    "hora_mensaje_manana": "09:00",
    "hora_resumen_semanal": "21:00",   # los domingos
    "min_aviso_evento": 60,
}


def ruta_bd() -> Path:
    return Path(os.getenv("PLANNING_DB", RUTA_POR_DEFECTO))


def conectar(ruta: str | os.PathLike | None = None, crear: bool = True) -> sqlite3.Connection:
    ruta = Path(ruta) if ruta else ruta_bd()
    if str(ruta) != ":memory:":
        ruta.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(ruta, timeout=10, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA busy_timeout = 10000")
    if crear:
        crear_esquema(conn)
    return conn


def crear_esquema(conn: sqlite3.Connection) -> None:
    conn.executescript(ESQUEMA)
    for clave, valor in CONFIG_POR_DEFECTO.items():
        conn.execute(
            "INSERT OR IGNORE INTO config (clave, valor) VALUES (?, ?)",
            (clave, json.dumps(valor, ensure_ascii=False)),
        )
    conn.commit()


def leer_config(conn: sqlite3.Connection) -> dict:
    cfg = dict(CONFIG_POR_DEFECTO)
    for fila in conn.execute("SELECT clave, valor FROM config WHERE clave NOT LIKE '\\_%' ESCAPE '\\'"):
        cfg[fila["clave"]] = json.loads(fila["valor"])
    return cfg


def guardar_config(conn: sqlite3.Connection, cambios: dict) -> dict:
    for clave, valor in cambios.items():
        if clave not in CONFIG_POR_DEFECTO:
            raise KeyError(clave)
        conn.execute(
            "INSERT INTO config (clave, valor) VALUES (?, ?) "
            "ON CONFLICT (clave) DO UPDATE SET valor = excluded.valor",
            (clave, json.dumps(valor, ensure_ascii=False)),
        )
    conn.commit()
    return leer_config(conn)


def leer_estado(conn: sqlite3.Connection, clave: str) -> str | None:
    """Valores internos (no editables desde la web), p. ej. el último mensaje enviado."""
    fila = conn.execute("SELECT valor FROM config WHERE clave = ?", ("_" + clave,)).fetchone()
    return json.loads(fila["valor"]) if fila else None


def guardar_estado(conn: sqlite3.Connection, clave: str, valor) -> None:
    conn.execute(
        "INSERT INTO config (clave, valor) VALUES (?, ?) "
        "ON CONFLICT (clave) DO UPDATE SET valor = excluded.valor",
        ("_" + clave, json.dumps(valor)),
    )
    conn.commit()

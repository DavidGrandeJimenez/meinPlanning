"""API de Mein Planning. Corre en la Raspberry Pi y es la única que escribe en el SQLite.

La web (Cloudflare Pages) le llega por Tailscale Funnel, que la publica en internet. Por eso toda
petición debe traer la cabecera X-Api-Key con el valor de API_KEY (la añade la función de Pages).
Sin API_KEY no responde, salvo en desarrollo con PLANNING_SIN_CLAVE=1.

Arranque:  uvicorn api.main:app --host 127.0.0.1 --port 8000
"""
import hmac
import json
import math
import os
import sqlite3
from contextlib import asynccontextmanager
from datetime import date
from typing import Literal

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, model_validator

from planning import logica
from planning.db import conectar, guardar_config, leer_config
from planning.rutina import generar_rutina

load_dotenv()

API_KEY = os.getenv("API_KEY", "")
SIN_CLAVE = os.getenv("PLANNING_SIN_CLAVE") == "1"  # solo para desarrollo en el PC
HORA = r"^([01]\d|2[0-3]):[0-5]\d$"


@asynccontextmanager
async def ciclo_vida(_app):
    conectar().close()  # crea el esquema y la configuración por defecto
    yield


# La documentación interactiva solo en desarrollo: en la Pi la API está publicada en internet
app = FastAPI(
    title="Mein Planning",
    lifespan=ciclo_vida,
    docs_url="/api/docs" if SIN_CLAVE else None,
    openapi_url="/api/openapi.json" if SIN_CLAVE else None,
    redoc_url=None,
)


def comprobar_clave(x_api_key: str = Header(default="")):
    if not API_KEY:
        if SIN_CLAVE:
            return
        raise HTTPException(503, "Falta API_KEY en el .env de la Raspberry Pi")
    if not hmac.compare_digest(x_api_key.encode(), API_KEY.encode()):
        raise HTTPException(401, "Clave de API incorrecta")


def bd():
    conn = conectar(crear=False)
    try:
        yield conn
    finally:
        conn.close()


@app.exception_handler(LookupError)
async def no_encontrado(_req, exc):
    return JSONResponse({"detail": str(exc)}, status_code=404)


@app.exception_handler(ValueError)
async def no_valido(_req, exc):
    return JSONResponse({"detail": str(exc)}, status_code=409)


Protegido = [Depends(comprobar_clave)]


# ---------------------------------------------------------------- modelos

class TareaEntrada(BaseModel):
    tipo: Literal["tarea", "objetivo", "habito", "evento"]
    titulo: str = Field(min_length=1, max_length=200)
    categoria: str = Field(default="personal", max_length=40)
    fecha: date | None = None
    hora_inicio: str | None = Field(default=None, pattern=HORA)
    hora_fin: str | None = Field(default=None, pattern=HORA)
    fecha_limite: date | None = None
    duracion_min: int | None = Field(default=None, ge=5, le=1440)
    total: int | None = Field(default=None, ge=1)
    unidad: str | None = Field(default=None, max_length=40)
    min_por_unidad: int | None = Field(default=None, ge=1, le=1440)
    dias_semana: list[int] | None = None  # hábitos: 0 = lunes ... 6 = domingo; vacío = todos
    prioridad: int = Field(default=2, ge=1, le=3)
    importante: bool = False
    ocupa: bool = True
    notas: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def segun_tipo(self):
        if self.tipo == "objetivo":
            if not self.total or not self.fecha_limite:
                raise ValueError("Un objetivo necesita cantidad total y fecha límite")
            self.fecha = self.fecha or logica.hoy()
        if self.tipo == "habito":
            dias = sorted(set(self.dias_semana or range(7)))
            if any(d < 0 or d > 6 for d in dias):
                raise ValueError("Los días de la semana van de 0 (lunes) a 6 (domingo)")
            self.dias_semana = dias
            self.duracion_min = self.duracion_min or 60
        else:
            self.dias_semana = None
        if self.tipo == "evento":
            if not self.fecha:
                raise ValueError("Un evento necesita fecha")
            if self.hora_fin and not self.hora_inicio:
                raise ValueError("Falta la hora de inicio")
        if self.fecha and self.fecha_limite and self.fecha_limite < self.fecha:
            raise ValueError("La fecha límite es anterior a la fecha")
        return self


CAMPOS_TAREA = list(TareaEntrada.model_fields)


class Marcar(BaseModel):
    clave: str
    hecho: bool = True
    fecha: date | None = None


class Progreso(BaseModel):
    cantidad: int = Field(ge=0)
    fecha: date | None = None


class Empezar(BaseModel):
    clave: str | None = None


class LimiteRepasos(BaseModel):
    max_repasos: int | None = Field(default=None, ge=0)  # None = sin límite


class TemaEntrada(BaseModel):
    bloque: int = Field(ge=1, le=4)
    numero: int = Field(ge=1)
    titulo: str = Field(min_length=1, max_length=200)
    orden: int | None = None


class RepasoCambio(BaseModel):
    fecha_prevista: date


# ---------------------------------------------------------------- utilidades

def _desde_ahora(dia: date) -> int:
    """Minuto desde el que planificar: ahora (redondeado a 5 min) si es hoy, el inicio del día si no."""
    if dia != logica.hoy():
        return 0
    t = logica.ahora()
    return math.ceil((t.hour * 60 + t.minute) / 5) * 5


def _tarea(conn, tarea_id: int) -> dict:
    fila = conn.execute("SELECT * FROM tareas WHERE id = ?", (tarea_id,)).fetchone()
    if fila is None:
        raise LookupError("Esa tarea no existe")
    t = dict(fila)
    t["dias_semana"] = json.loads(t["dias_semana"]) if t["dias_semana"] else None
    if t["tipo"] == "objetivo":
        t["cuota_hoy"] = logica.cuota_objetivo(conn, fila, logica.hoy(), logica.hoy())
    return t


def _valores(entrada: TareaEntrada) -> list:
    datos = entrada.model_dump()
    if datos["dias_semana"] is not None:
        datos["dias_semana"] = json.dumps(datos["dias_semana"])
    return [d.isoformat() if isinstance(d, date) else d for d in (datos[c] for c in CAMPOS_TAREA)]


# ---------------------------------------------------------------- rutas

@app.get("/api/salud")
def salud():
    return {"ok": True, "hoy": logica.hoy().isoformat()}


@app.get("/api/hoy", dependencies=Protegido)
def ver_dia(fecha: date | None = None, conn: sqlite3.Connection = Depends(bd)):
    hoy = logica.hoy()
    dia = fecha or hoy
    logica.posponer_tareas(conn, hoy)
    cfg = leer_config(conn)
    items = logica.items_del_dia(conn, dia, cfg, hoy)
    eventos = logica.eventos_del_dia(conn, dia)
    ajustes = logica.ajustes_dia(conn, dia)
    empezar_con = ajustes["empezar_con"]
    rutina = generar_rutina(items, eventos, cfg, dia, _desde_ahora(dia), empezar_con)
    return {
        "fecha": dia.isoformat(),
        "es_hoy": dia == hoy,
        "items": items,
        "eventos": eventos,
        "empezar_con": empezar_con,
        "max_repasos": ajustes["max_repasos"],
        "rutina": rutina,
        "temario": logica.resumen_temario(conn, hoy, cfg),
    }


@app.put("/api/dias/{fecha}/empezar", dependencies=Protegido)
def elegir_inicio(fecha: date, datos: Empezar, conn: sqlite3.Connection = Depends(bd)):
    return logica.guardar_ajustes_dia(conn, fecha, empezar_con=datos.clave)


@app.put("/api/dias/{fecha}/limite-repasos", dependencies=Protegido)
def limitar_repasos(fecha: date, datos: LimiteRepasos, conn: sqlite3.Connection = Depends(bd)):
    """Excepción de un día: como mucho N repasos (los más atrasados). Los demás siguen pendientes."""
    return logica.guardar_ajustes_dia(conn, fecha, max_repasos=datos.max_repasos)


@app.post("/api/marcar", dependencies=Protegido)
def marcar(datos: Marcar, conn: sqlite3.Connection = Depends(bd)):
    logica.marcar_item(conn, datos.clave, datos.fecha or logica.hoy(), datos.hecho)
    return {"ok": True}


@app.post("/api/objetivos/{obj_id}/progreso", dependencies=Protegido)
def progreso(obj_id: int, datos: Progreso, conn: sqlite3.Connection = Depends(bd)):
    logica.registrar_progreso(conn, obj_id, datos.fecha or logica.hoy(), datos.cantidad)
    return _tarea(conn, obj_id)


@app.get("/api/tareas", dependencies=Protegido)
def listar_tareas(
    tipo: Literal["tarea", "objetivo", "habito", "evento"] | None = None,
    estado: Literal["pendientes", "hechas", "todas"] = "pendientes",
    conn: sqlite3.Connection = Depends(bd),
):
    logica.posponer_tareas(conn, logica.hoy())
    condiciones, params = [], []
    if tipo:
        condiciones.append("tipo = ?")
        params.append(tipo)
    hoy = logica.hoy().isoformat()
    if estado == "pendientes":
        # Los eventos pasados cuentan como hechos
        condiciones.append("hecha_fecha IS NULL AND NOT (tipo = 'evento' AND COALESCE(fecha_limite, fecha) < ?)")
        params.append(hoy)
    elif estado == "hechas":
        condiciones.append("(hecha_fecha IS NOT NULL OR (tipo = 'evento' AND COALESCE(fecha_limite, fecha) < ?))")
        params.append(hoy)
    where = f"WHERE {' AND '.join(condiciones)}" if condiciones else ""
    filas = conn.execute(
        f"SELECT id FROM tareas {where} ORDER BY fecha IS NULL, fecha, hora_inicio, prioridad DESC, id", params
    ).fetchall()
    return [_tarea(conn, f["id"]) for f in filas]


@app.get("/api/tareas/{tarea_id}", dependencies=Protegido)
def ver_tarea(tarea_id: int, conn: sqlite3.Connection = Depends(bd)):
    return _tarea(conn, tarea_id)


@app.post("/api/tareas", status_code=201, dependencies=Protegido)
def crear_tarea(entrada: TareaEntrada, conn: sqlite3.Connection = Depends(bd)):
    cur = conn.execute(
        f"INSERT INTO tareas ({', '.join(CAMPOS_TAREA)}) VALUES ({', '.join('?' * len(CAMPOS_TAREA))})",
        _valores(entrada),
    )
    conn.commit()
    return _tarea(conn, cur.lastrowid)


@app.put("/api/tareas/{tarea_id}", dependencies=Protegido)
def editar_tarea(tarea_id: int, entrada: TareaEntrada, conn: sqlite3.Connection = Depends(bd)):
    actual = _tarea(conn, tarea_id)
    cambios = {c: v for c, v in zip(CAMPOS_TAREA, _valores(entrada))}
    # Si se mueve a otro día, deja de contar como pospuesta; si cambia la hora, se vuelve a avisar
    if cambios["fecha"] != actual["fecha"]:
        cambios["veces_pospuesta"] = 0
    if cambios["fecha"] != actual["fecha"] or cambios["hora_inicio"] != actual["hora_inicio"]:
        cambios["recordado"] = 0
    conn.execute(
        f"UPDATE tareas SET {', '.join(f'{c} = ?' for c in cambios)} WHERE id = ?",
        [*cambios.values(), tarea_id],
    )
    conn.commit()
    if actual["tipo"] == "objetivo" and entrada.tipo == "objetivo":
        # Recalcula si está cumplido con el nuevo total
        hecho = conn.execute("SELECT COALESCE(SUM(cantidad), 0) FROM progreso WHERE tarea_id = ?", (tarea_id,)).fetchone()[0]
        conn.execute(
            "UPDATE tareas SET hecha_fecha = CASE WHEN ? >= total THEN COALESCE(hecha_fecha, ?) END WHERE id = ?",
            (hecho, logica.hoy().isoformat(), tarea_id),
        )
        conn.commit()
    return _tarea(conn, tarea_id)


@app.delete("/api/tareas/{tarea_id}", status_code=204, dependencies=Protegido)
def borrar_tarea(tarea_id: int, conn: sqlite3.Connection = Depends(bd)):
    _tarea(conn, tarea_id)
    conn.execute("DELETE FROM tareas WHERE id = ?", (tarea_id,))
    conn.commit()


@app.get("/api/temario", dependencies=Protegido)
def temario(conn: sqlite3.Connection = Depends(bd)):
    cfg = leer_config(conn)
    hoy = logica.hoy()
    return {"resumen": logica.resumen_temario(conn, hoy, cfg), "temas": logica.temario_completo(conn, hoy, cfg)}


@app.post("/api/temas", status_code=201, dependencies=Protegido)
def crear_tema(entrada: TemaEntrada, conn: sqlite3.Connection = Depends(bd)):
    orden = entrada.orden or conn.execute("SELECT COALESCE(MAX(orden), 0) + 1 FROM temas").fetchone()[0]
    conn.execute(
        "INSERT INTO temas (orden, bloque, numero, titulo) VALUES (?, ?, ?, ?)",
        (orden, entrada.bloque, entrada.numero, entrada.titulo),
    )
    conn.commit()
    return temario(conn)


@app.put("/api/temas/{tema_id}", dependencies=Protegido)
def editar_tema(tema_id: int, entrada: TemaEntrada, conn: sqlite3.Connection = Depends(bd)):
    cur = conn.execute(
        "UPDATE temas SET bloque = ?, numero = ?, titulo = ?, orden = COALESCE(?, orden) WHERE id = ?",
        (entrada.bloque, entrada.numero, entrada.titulo, entrada.orden, tema_id),
    )
    if not cur.rowcount:
        raise LookupError("Ese tema no existe")
    conn.commit()
    return temario(conn)


@app.delete("/api/temas/{tema_id}", status_code=204, dependencies=Protegido)
def borrar_tema(tema_id: int, conn: sqlite3.Connection = Depends(bd)):
    if not conn.execute("DELETE FROM temas WHERE id = ?", (tema_id,)).rowcount:
        raise LookupError("Ese tema no existe")
    conn.commit()


@app.put("/api/repasos/{repaso_id}", dependencies=Protegido)
def mover_repaso(repaso_id: int, datos: RepasoCambio, conn: sqlite3.Connection = Depends(bd)):
    cur = conn.execute(
        "UPDATE repasos SET fecha_prevista = ? WHERE id = ? AND hecho_fecha IS NULL",
        (datos.fecha_prevista.isoformat(), repaso_id),
    )
    if not cur.rowcount:
        raise LookupError("Ese repaso no existe o ya está hecho")
    conn.commit()
    return {"ok": True}


@app.get("/api/calendario", dependencies=Protegido)
def ver_calendario(desde: date, hasta: date, conn: sqlite3.Connection = Depends(bd)):
    if hasta < desde or (hasta - desde).days > 62:
        raise HTTPException(422, "El rango debe ser de 1 a 63 días")
    logica.posponer_tareas(conn, logica.hoy())
    return logica.calendario(conn, desde, hasta)


@app.get("/api/semana", dependencies=Protegido)
def ver_semana(fecha: date | None = None, conn: sqlite3.Connection = Depends(bd)):
    return logica.historial_semana(conn, fecha or logica.hoy())


@app.get("/api/config", dependencies=Protegido)
def ver_config(conn: sqlite3.Connection = Depends(bd)):
    return leer_config(conn)


@app.put("/api/config", dependencies=Protegido)
def cambiar_config(cambios: dict, conn: sqlite3.Connection = Depends(bd)):
    try:
        return guardar_config(conn, cambios)
    except KeyError as e:
        raise HTTPException(422, f"Opción desconocida: {e.args[0]}")

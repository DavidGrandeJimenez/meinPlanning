"""Reglas del planificador: repasos espaciados, siguiente tema del temario, tareas pospuestas y objetivos.

Todas las fechas son de Europe/Madrid y se guardan como texto ISO (AAAA-MM-DD).
"""
import json
import math
import sqlite3
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from .db import leer_config

ZONA = ZoneInfo("Europe/Madrid")


def ahora() -> datetime:
    return datetime.now(ZONA)


def hoy() -> date:
    return ahora().date()


def iso(d: date) -> str:
    return d.isoformat()


def fecha(texto: str | None) -> date | None:
    return date.fromisoformat(texto) if texto else None


# ---------------------------------------------------------------- repasos

def intervalo_repaso(n: int) -> int:
    """Días entre el paso anterior (estudio o repaso n-1) y el repaso n."""
    if n == 1:
        return 2
    if n == 2:
        return 7
    return 21


def marcar_tema_estudiado(conn: sqlite3.Connection, tema_id: int, dia: date, hecho: bool = True) -> None:
    tema = conn.execute("SELECT * FROM temas WHERE id = ?", (tema_id,)).fetchone()
    if tema is None:
        raise LookupError("Ese tema no existe")
    if hecho:
        if tema["estudiado_fecha"]:
            return
        conn.execute("UPDATE temas SET estudiado_fecha = ? WHERE id = ?", (iso(dia), tema_id))
        conn.execute(
            "INSERT INTO repasos (tema_id, n, fecha_prevista) VALUES (?, 1, ?)",
            (tema_id, iso(dia + timedelta(days=intervalo_repaso(1)))),
        )
    else:
        hechos = conn.execute(
            "SELECT COUNT(*) FROM repasos WHERE tema_id = ? AND hecho_fecha IS NOT NULL", (tema_id,)
        ).fetchone()[0]
        if hechos:
            raise ValueError("Ese tema ya tiene repasos hechos: desmárcalos primero")
        conn.execute("DELETE FROM repasos WHERE tema_id = ?", (tema_id,))
        conn.execute("UPDATE temas SET estudiado_fecha = NULL WHERE id = ?", (tema_id,))
    conn.commit()


def marcar_repaso(conn: sqlite3.Connection, repaso_id: int, dia: date, hecho: bool = True) -> None:
    """Al hacer un repaso se programa el siguiente contando desde el día en que se ha hecho."""
    rep = conn.execute("SELECT * FROM repasos WHERE id = ?", (repaso_id,)).fetchone()
    if rep is None:
        raise LookupError("Ese repaso no existe")
    siguiente = rep["n"] + 1
    if hecho:
        if rep["hecho_fecha"]:
            return
        conn.execute("UPDATE repasos SET hecho_fecha = ? WHERE id = ?", (iso(dia), repaso_id))
        conn.execute(
            "INSERT OR IGNORE INTO repasos (tema_id, n, fecha_prevista) VALUES (?, ?, ?)",
            (rep["tema_id"], siguiente, iso(dia + timedelta(days=intervalo_repaso(siguiente)))),
        )
    else:
        sig = conn.execute(
            "SELECT * FROM repasos WHERE tema_id = ? AND n = ?", (rep["tema_id"], siguiente)
        ).fetchone()
        if sig is not None and sig["hecho_fecha"]:
            raise ValueError("El repaso siguiente ya está hecho: desmárcalo primero")
        conn.execute("DELETE FROM repasos WHERE tema_id = ? AND n = ?", (rep["tema_id"], siguiente))
        conn.execute("UPDATE repasos SET hecho_fecha = NULL WHERE id = ?", (repaso_id,))
    conn.commit()


# ---------------------------------------------------------------- temario

def siguiente_tema(conn: sqlite3.Connection) -> sqlite3.Row | None:
    """El primer tema sin estudiar, en el orden del temario."""
    return conn.execute(
        "SELECT * FROM temas WHERE estudiado_fecha IS NULL ORDER BY orden, id LIMIT 1"
    ).fetchone()


def resumen_temario(conn: sqlite3.Connection, dia: date, cfg: dict) -> dict:
    total = conn.execute("SELECT COUNT(*) FROM temas").fetchone()[0]
    estudiados = conn.execute("SELECT COUNT(*) FROM temas WHERE estudiado_fecha IS NOT NULL").fetchone()[0]
    pendientes = total - estudiados
    objetivo = fecha(cfg["fecha_objetivo_temario"])
    dias = max(0, (objetivo - dia).days + 1)
    repasos_hoy = conn.execute(
        "SELECT COUNT(*) FROM repasos WHERE hecho_fecha IS NULL AND fecha_prevista <= ?", (iso(dia),)
    ).fetchone()[0]
    atrasados = conn.execute(
        "SELECT COUNT(*) FROM repasos WHERE hecho_fecha IS NULL AND fecha_prevista < ?", (iso(dia),)
    ).fetchone()[0]
    por_bloque = [
        dict(f)
        for f in conn.execute(
            "SELECT bloque, COUNT(*) AS total, COUNT(estudiado_fecha) AS estudiados "
            "FROM temas GROUP BY bloque ORDER BY bloque"
        )
    ]
    return {
        "total": total,
        "estudiados": estudiados,
        "pendientes": pendientes,
        "fecha_objetivo": iso(objetivo),
        "dias_restantes": dias,
        "temas_por_semana": round(pendientes / dias * 7, 1) if dias else pendientes,
        "repasos_hoy": repasos_hoy,
        "repasos_atrasados": atrasados,
        "por_bloque": por_bloque,
    }


def temario_completo(conn: sqlite3.Connection, dia: date, cfg: dict) -> list[dict]:
    siguiente = siguiente_tema(conn)
    temas = []
    for t in conn.execute("SELECT * FROM temas ORDER BY orden, id"):
        repasos = [
            dict(r)
            for r in conn.execute("SELECT * FROM repasos WHERE tema_id = ? ORDER BY n", (t["id"],))
        ]
        pendiente = next((r for r in repasos if not r["hecho_fecha"]), None)
        temas.append({
            **dict(t),
            "repasos": repasos,
            "repasos_hechos": sum(1 for r in repasos if r["hecho_fecha"]),
            "proximo_repaso": pendiente,
            "es_siguiente": siguiente is not None and t["id"] == siguiente["id"],
        })
    return temas


# ---------------------------------------------------------------- tareas

def posponer_tareas(conn: sqlite3.Connection, dia: date) -> int:
    """Las tareas de días pasados que no se hicieron pasan a hoy."""
    cur = conn.execute(
        "UPDATE tareas SET veces_pospuesta = veces_pospuesta + CAST(julianday(?) - julianday(fecha) AS INTEGER), "
        "fecha = ? WHERE tipo = 'tarea' AND hecha_fecha IS NULL AND fecha IS NOT NULL AND fecha < ?",
        (iso(dia), iso(dia), iso(dia)),
    )
    conn.commit()
    return cur.rowcount


def _sumar_progreso(conn, tarea_id: int, condicion: str, dia: date) -> int:
    return conn.execute(
        f"SELECT COALESCE(SUM(cantidad), 0) FROM progreso WHERE tarea_id = ? AND fecha {condicion} ?",
        (tarea_id, iso(dia)),
    ).fetchone()[0]


def cuota_objetivo(conn: sqlite3.Connection, obj: sqlite3.Row, dia: date, hoy_: date) -> dict:
    """Cuánto toca hacer un día para llegar a tiempo, repartiendo lo que queda a partes iguales."""
    limite = fecha(obj["fecha_limite"])
    total = obj["total"] or 0
    hecho_total = _sumar_progreso(conn, obj["id"], "<=", date.max)
    if dia > hoy_:
        # Previsión: lo que quede, repartido desde mañana
        restante = max(0, total - hecho_total)
        dias = max(1, (limite - hoy_).days)
        cuota = math.ceil(restante / dias) if restante else 0
        hecho_dia = 0
    else:
        hecho_antes = _sumar_progreso(conn, obj["id"], "<", dia)
        hecho_dia = _sumar_progreso(conn, obj["id"], "=", dia)
        restante = max(0, total - hecho_antes)
        dias = max(1, (limite - dia).days + 1)
        cuota = math.ceil(restante / dias) if restante else 0
    return {
        "total": total,
        "hecho_total": hecho_total,
        "restante_total": max(0, total - hecho_total),
        "cuota": cuota,
        "hecho_dia": hecho_dia,
        "dias_restantes": max(0, (limite - dia).days + 1),
    }


def registrar_progreso(conn: sqlite3.Connection, obj_id: int, dia: date, cantidad: int) -> None:
    """Fija lo hecho ese día (no suma: así se puede corregir)."""
    obj = conn.execute("SELECT * FROM tareas WHERE id = ? AND tipo = 'objetivo'", (obj_id,)).fetchone()
    if obj is None:
        raise LookupError("Ese objetivo no existe")
    conn.execute("DELETE FROM progreso WHERE tarea_id = ? AND fecha = ?", (obj_id, iso(dia)))
    if cantidad:
        conn.execute(
            "INSERT INTO progreso (tarea_id, fecha, cantidad) VALUES (?, ?, ?)", (obj_id, iso(dia), cantidad)
        )
    hecho = _sumar_progreso(conn, obj_id, "<=", date.max)
    if hecho >= (obj["total"] or 0):
        if not obj["hecha_fecha"]:
            conn.execute("UPDATE tareas SET hecha_fecha = ? WHERE id = ?", (iso(dia), obj_id))
    else:
        conn.execute("UPDATE tareas SET hecha_fecha = NULL WHERE id = ?", (obj_id,))
    conn.commit()


def marcar_tarea(conn: sqlite3.Connection, tarea_id: int, dia: date, hecho: bool = True) -> None:
    t = conn.execute("SELECT * FROM tareas WHERE id = ?", (tarea_id,)).fetchone()
    if t is None:
        raise LookupError("Esa tarea no existe")
    if t["tipo"] == "habito":
        marcar_habito(conn, tarea_id, dia, hecho)
        return
    if t["tipo"] == "objetivo":
        if hecho:
            c = cuota_objetivo(conn, t, dia, dia)
            registrar_progreso(conn, tarea_id, dia, max(c["cuota"], c["hecho_dia"]))
        else:
            registrar_progreso(conn, tarea_id, dia, 0)
        return
    conn.execute("UPDATE tareas SET hecha_fecha = ? WHERE id = ?", (iso(dia) if hecho else None, tarea_id))
    conn.commit()


def marcar_item(conn: sqlite3.Connection, clave: str, dia: date, hecho: bool = True) -> None:
    tipo, _, ident = clave.partition(":")
    if not ident.isdigit():
        raise LookupError("Clave no válida")
    ident = int(ident)
    if tipo == "tema":
        marcar_tema_estudiado(conn, ident, dia, hecho)
    elif tipo == "repaso":
        marcar_repaso(conn, ident, dia, hecho)
    elif tipo in ("tarea", "objetivo"):
        marcar_tarea(conn, ident, dia, hecho)
    elif tipo == "habito":
        marcar_habito(conn, ident, dia, hecho)
    else:
        raise LookupError("Clave no válida")


# ---------------------------------------------------------------- hábitos

def dias_habito(h) -> list[int]:
    return json.loads(h["dias_semana"]) if h["dias_semana"] else list(range(7))


def toca_habito(h, dia: date) -> bool:
    inicio, fin = fecha(h["fecha"]), fecha(h["fecha_limite"])
    return (
        (inicio is None or inicio <= dia)
        and (fin is None or dia <= fin)
        and dia.weekday() in dias_habito(h)
    )


def marcar_habito(conn: sqlite3.Connection, habito_id: int, dia: date, hecho: bool = True) -> None:
    """Un hábito se marca por día (en la tabla de progreso), no de una vez."""
    h = conn.execute("SELECT * FROM tareas WHERE id = ? AND tipo = 'habito'", (habito_id,)).fetchone()
    if h is None:
        raise LookupError("Ese hábito no existe")
    conn.execute("DELETE FROM progreso WHERE tarea_id = ? AND fecha = ?", (habito_id, iso(dia)))
    if hecho:
        conn.execute("INSERT INTO progreso (tarea_id, fecha, cantidad) VALUES (?, ?, 1)", (habito_id, iso(dia)))
    conn.commit()


# ---------------------------------------------------------------- ajustes de un día

def ajustes_dia(conn: sqlite3.Connection, dia: date) -> dict:
    fila = conn.execute("SELECT empezar_con, max_repasos FROM dias WHERE fecha = ?", (iso(dia),)).fetchone()
    return dict(fila) if fila else {"empezar_con": None, "max_repasos": None}


def guardar_ajustes_dia(conn: sqlite3.Connection, dia: date, **cambios) -> dict:
    actual = ajustes_dia(conn, dia)
    actual.update(cambios)
    conn.execute(
        "INSERT INTO dias (fecha, empezar_con, max_repasos) VALUES (?, ?, ?) ON CONFLICT (fecha) "
        "DO UPDATE SET empezar_con = excluded.empezar_con, max_repasos = excluded.max_repasos",
        (iso(dia), actual["empezar_con"], actual["max_repasos"]),
    )
    conn.commit()
    return actual


# ---------------------------------------------------------------- vista de un día

def eventos_del_dia(conn: sqlite3.Connection, dia: date) -> list[dict]:
    filas = conn.execute(
        "SELECT * FROM tareas WHERE tipo = 'evento' AND fecha <= ? AND COALESCE(fecha_limite, fecha) >= ? "
        "ORDER BY hora_inicio IS NULL, hora_inicio",
        (iso(dia), iso(dia)),
    ).fetchall()
    return [dict(f) for f in filas]


def items_del_dia(conn: sqlite3.Connection, dia: date, cfg: dict | None = None, hoy_: date | None = None) -> list[dict]:
    """Lo que hay que hacer un día (hoy o futuro). Para hoy incluye lo atrasado y lo ya hecho hoy."""
    cfg = cfg or leer_config(conn)
    hoy_ = hoy_ or hoy()
    es_hoy = dia == hoy_
    items: list[dict] = []

    # Repasos
    if es_hoy:
        repasos = conn.execute(
            "SELECT r.*, t.titulo, t.bloque, t.numero FROM repasos r JOIN temas t ON t.id = r.tema_id "
            "WHERE (r.hecho_fecha IS NULL AND r.fecha_prevista <= ?) OR r.hecho_fecha = ? "
            "ORDER BY r.fecha_prevista, t.orden",
            (iso(dia), iso(dia)),
        ).fetchall()
    else:
        repasos = conn.execute(
            "SELECT r.*, t.titulo, t.bloque, t.numero FROM repasos r JOIN temas t ON t.id = r.tema_id "
            "WHERE r.hecho_fecha IS NULL AND r.fecha_prevista = ? ORDER BY t.orden",
            (iso(dia),),
        ).fetchall()
    limite = ajustes_dia(conn, dia)["max_repasos"]
    if limite is not None:
        # Excepción de ese día: como mucho N repasos (contando los ya hechos); primero los más atrasados
        hechos = [r for r in repasos if r["hecho_fecha"]]
        pendientes = [r for r in repasos if not r["hecho_fecha"]]
        repasos = hechos + pendientes[: max(0, limite - len(hechos))]
    for r in repasos:
        retraso = (dia - fecha(r["fecha_prevista"])).days if not r["hecho_fecha"] else 0
        items.append({
            "clave": f"repaso:{r['id']}",
            "tipo": "repaso",
            "titulo": r["titulo"],
            "detalle": f"Repaso {r['n']} · B{r['bloque']} T{r['numero']}"
            + (f" · {retraso} d de retraso" if retraso > 0 else ""),
            "duracion_min": cfg["min_repaso"],
            "hecho": bool(r["hecho_fecha"]),
            "prioridad": 3 if retraso > 0 else 2,
            "fecha_ref": r["fecha_prevista"],
            "n": r["n"], "bloque": r["bloque"], "numero": r["numero"], "retraso": retraso,
        })

    # Tema nuevo: hoy, el siguiente sin estudiar (o los que ya hayas estudiado hoy).
    # No se planifica a días futuros: el siguiente sale cada día hasta que lo marques.
    if es_hoy:
        temas = conn.execute(
            "SELECT * FROM temas WHERE estudiado_fecha = ? ORDER BY orden, id", (iso(dia),)
        ).fetchall()
        if not temas:
            siguiente = siguiente_tema(conn)
            temas = [siguiente] if siguiente else []
        for tema in temas:
            items.append({
                "clave": f"tema:{tema['id']}",
                "tipo": "tema",
                "titulo": tema["titulo"],
                "detalle": f"Estudiar · B{tema['bloque']} T{tema['numero']}",
                "duracion_min": cfg["min_tema_nuevo"],
                "hecho": bool(tema["estudiado_fecha"]),
                "prioridad": 2,
                "fecha_ref": None,
                "bloque": tema["bloque"], "numero": tema["numero"],
            })

    # Objetivos con cuota
    for obj in conn.execute(
        "SELECT * FROM tareas WHERE tipo = 'objetivo' AND COALESCE(fecha, '0000') <= ? "
        "AND (hecha_fecha IS NULL OR hecha_fecha = ?) ORDER BY fecha_limite",
        (iso(dia), iso(dia)),
    ).fetchall():
        c = cuota_objetivo(conn, obj, dia, hoy_)
        if c["cuota"] == 0 and c["hecho_dia"] == 0:
            continue
        falta = max(0, c["cuota"] - c["hecho_dia"])
        unidad = obj["unidad"] or "unidades"
        items.append({
            "clave": f"objetivo:{obj['id']}",
            "tipo": "objetivo",
            "titulo": obj["titulo"],
            "detalle": f"{c['cuota']} {unidad} hoy · quedan {c['restante_total']} en {c['dias_restantes']} d",
            "duracion_min": falta * (obj["min_por_unidad"] or 30),
            "hecho": falta == 0,
            "prioridad": obj["prioridad"] + (1 if c["dias_restantes"] <= 3 else 0),
            "categoria": obj["categoria"],
            "cuota": c,
            "unidad": unidad,
            "fecha_ref": obj["fecha_limite"],
        })

    # Hábitos que tocan ese día de la semana
    for h in conn.execute("SELECT * FROM tareas WHERE tipo = 'habito' ORDER BY prioridad DESC, id").fetchall():
        if not toca_habito(h, dia):
            continue
        hecho = _sumar_progreso(conn, h["id"], "=", dia) > 0
        items.append({
            "clave": f"habito:{h['id']}",
            "tipo": "habito",
            "titulo": h["titulo"],
            "detalle": "Cada día" if len(dias_habito(h)) == 7 else "Hábito",
            "duracion_min": h["duracion_min"] or 30,
            "hecho": hecho,
            "prioridad": h["prioridad"],
            "categoria": h["categoria"],
            "fecha_ref": None,
        })

    # Tareas sueltas (tras posponer, las atrasadas ya tienen fecha de hoy)
    if es_hoy:
        tareas = conn.execute(
            "SELECT * FROM tareas WHERE tipo = 'tarea' AND ((hecha_fecha IS NULL AND fecha <= ?) OR hecha_fecha = ?) "
            "ORDER BY prioridad DESC, id",
            (iso(dia), iso(dia)),
        ).fetchall()
    else:
        tareas = conn.execute(
            "SELECT * FROM tareas WHERE tipo = 'tarea' AND hecha_fecha IS NULL AND fecha = ? ORDER BY prioridad DESC, id",
            (iso(dia),),
        ).fetchall()
    for t in tareas:
        detalle = []
        if t["fecha_limite"]:
            dias = (fecha(t["fecha_limite"]) - dia).days
            detalle.append("vence hoy" if dias == 0 else (f"vencida hace {-dias} d" if dias < 0 else f"vence en {dias} d"))
        if t["veces_pospuesta"]:
            detalle.append(f"pospuesta {t['veces_pospuesta']} d")
        items.append({
            "clave": f"tarea:{t['id']}",
            "tipo": "tarea",
            "titulo": t["titulo"],
            "detalle": " · ".join(detalle),
            "duracion_min": t["duracion_min"] or 30,
            "hecho": bool(t["hecha_fecha"]),
            "prioridad": t["prioridad"],
            "categoria": t["categoria"],
            "veces_pospuesta": t["veces_pospuesta"],
            "fecha_ref": t["fecha"],
        })
    return items


# ---------------------------------------------------------------- calendario e historial

def calendario(conn: sqlite3.Connection, desde: date, hasta: date, cfg: dict | None = None,
               hoy_: date | None = None) -> dict:
    """Resumen por día de un rango: eventos, entregas, temas y repasos previstos o hechos."""
    cfg = cfg or leer_config(conn)
    hoy_ = hoy_ or hoy()
    siguiente = siguiente_tema(conn)
    dias = {}
    d = desde
    while d <= hasta:
        k = iso(d)
        info = {"eventos": eventos_del_dia(conn, d)}
        info["entregas"] = [
            dict(f) for f in conn.execute(
                "SELECT id, titulo, tipo, categoria, hecha_fecha FROM tareas WHERE fecha_limite = ? AND tipo != 'evento'",
                (k,),
            )
        ]
        info["temas"] = [
            {"titulo": f["titulo"], "hecho": True}
            for f in conn.execute("SELECT titulo FROM temas WHERE estudiado_fecha = ?", (k,))
        ]
        if d == hoy_ and not info["temas"] and siguiente:
            info["temas"].append({"titulo": siguiente["titulo"], "hecho": False})
        # Pasado: solo lo hecho. Hoy: también lo atrasado. Futuro: lo previsto para ese día.
        if d < hoy_:
            pendientes = "0"
        elif d == hoy_:
            pendientes = "r.hecho_fecha IS NULL AND r.fecha_prevista <= :k"
        else:
            pendientes = "r.hecho_fecha IS NULL AND r.fecha_prevista = :k"
        info["repasos"] = [
            {"titulo": f["titulo"], "n": f["n"], "hecho": bool(f["hecho_fecha"])}
            for f in conn.execute(
                "SELECT r.n, r.hecho_fecha, t.titulo FROM repasos r JOIN temas t ON t.id = r.tema_id "
                f"WHERE r.hecho_fecha = :k OR ({pendientes}) ORDER BY t.orden",
                {"k": k},
            )
        ]
        info["tareas"] = [
            dict(f) for f in conn.execute(
                "SELECT id, titulo, categoria, hecha_fecha FROM tareas WHERE tipo = 'tarea' AND "
                "(hecha_fecha = ? OR (hecha_fecha IS NULL AND fecha = ?))",
                (k, k),
            )
        ]
        dias[k] = info
        d += timedelta(days=1)
    return dias


def lunes_de(d: date) -> date:
    return d - timedelta(days=d.weekday())


def historial_semana(conn: sqlite3.Connection, dia: date) -> dict:
    """Lo conseguido de lunes a domingo, con los eventos importantes destacados."""
    lunes = lunes_de(dia)
    domingo = lunes + timedelta(days=6)
    dias = []
    totales = {"temas": 0, "repasos": 0, "tareas": 0, "objetivos": {}, "habitos": {}}
    destacados = []
    for i in range(7):
        d = lunes + timedelta(days=i)
        k = iso(d)
        temas = [dict(f) for f in conn.execute(
            "SELECT id, titulo, bloque, numero FROM temas WHERE estudiado_fecha = ? ORDER BY orden", (k,))]
        repasos = [dict(f) for f in conn.execute(
            "SELECT r.id, r.n, t.titulo FROM repasos r JOIN temas t ON t.id = r.tema_id "
            "WHERE r.hecho_fecha = ? ORDER BY t.orden", (k,))]
        tareas = [dict(f) for f in conn.execute(
            "SELECT id, titulo, categoria, importante FROM tareas WHERE tipo = 'tarea' AND hecha_fecha = ?", (k,))]
        progreso = [dict(f) for f in conn.execute(
            "SELECT t.id, t.titulo, t.unidad, SUM(p.cantidad) AS cantidad FROM progreso p "
            "JOIN tareas t ON t.id = p.tarea_id WHERE p.fecha = ? AND t.tipo = 'objetivo' GROUP BY t.id", (k,))]
        habitos = [dict(f) for f in conn.execute(
            "SELECT t.id, t.titulo FROM progreso p JOIN tareas t ON t.id = p.tarea_id "
            "WHERE p.fecha = ? AND t.tipo = 'habito' ORDER BY t.id", (k,))]
        completados = [dict(f) for f in conn.execute(
            "SELECT id, titulo FROM tareas WHERE tipo = 'objetivo' AND hecha_fecha = ?", (k,))]
        eventos = eventos_del_dia(conn, d)
        dias.append({
            "fecha": k, "temas": temas, "repasos": repasos, "tareas": tareas,
            "progreso": progreso, "habitos": habitos, "objetivos_completados": completados, "eventos": eventos,
        })
        totales["temas"] += len(temas)
        totales["repasos"] += len(repasos)
        totales["tareas"] += len(tareas)
        for hb in habitos:
            totales["habitos"].setdefault(hb["id"], {"titulo": hb["titulo"], "dias": 0})["dias"] += 1
        for p in progreso:
            o = totales["objetivos"].setdefault(p["id"], {"titulo": p["titulo"], "unidad": p["unidad"], "cantidad": 0})
            o["cantidad"] += p["cantidad"]
        for e in eventos:
            if e["importante"] and e["fecha"] == k:
                destacados.append({"fecha": k, "tipo": "evento", "titulo": e["titulo"], "categoria": e["categoria"]})
        for t in tareas:
            if t["importante"]:
                destacados.append({"fecha": k, "tipo": "tarea", "titulo": t["titulo"], "categoria": t["categoria"]})
        for o in completados:
            destacados.append({"fecha": k, "tipo": "objetivo", "titulo": f"Objetivo cumplido: {o['titulo']}"})
    totales["objetivos"] = list(totales["objetivos"].values())
    # Hábitos activos aunque no se hayan hecho ningún día (para ver "0 de 7")
    for h in conn.execute("SELECT * FROM tareas WHERE tipo = 'habito'").fetchall():
        posibles = sum(1 for i in range(7) if toca_habito(h, lunes + timedelta(days=i)))
        if posibles:
            totales["habitos"].setdefault(h["id"], {"titulo": h["titulo"], "dias": 0})["de"] = posibles
    totales["habitos"] = [v for v in totales["habitos"].values() if "de" in v]
    return {"desde": iso(lunes), "hasta": iso(domingo), "dias": dias, "totales": totales, "destacados": destacados}

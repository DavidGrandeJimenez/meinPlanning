"""Textos que envía el bot (HTML de Telegram). Sin IA: solo plantillas con los datos."""
from datetime import date
from html import escape

from . import logica
from .db import leer_config

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]

MAX_LISTA = 8


def fecha_larga(d: date) -> str:
    return f"{DIAS[d.weekday()]} {d.day} de {MESES[d.month - 1]}"


def fecha_corta(d: date) -> str:
    return f"{d.day} {MESES[d.month - 1][:3]}"


def _lista(lineas: list[str]) -> list[str]:
    if len(lineas) <= MAX_LISTA:
        return lineas
    return lineas[:MAX_LISTA] + [f"• … y {len(lineas) - MAX_LISTA} más"]


def _evento(ev: dict) -> str:
    hora = ev["hora_inicio"] or "Todo el día"
    if ev["hora_inicio"] and ev["hora_fin"]:
        hora += f"–{ev['hora_fin']}"
    estrella = " ⭐" if ev["importante"] else ""
    return f"• {hora} {escape(ev['titulo'])}{estrella}"


def mensaje_manana(conn, dia: date, web_url: str = "") -> str:
    cfg = leer_config(conn)
    logica.posponer_tareas(conn, dia)
    items = [i for i in logica.items_del_dia(conn, dia, cfg, dia) if not i["hecho"]]
    eventos = logica.eventos_del_dia(conn, dia)
    temario = logica.resumen_temario(conn, dia, cfg)

    partes = [f"☀️ <b>Buenos días</b> · {fecha_larga(dia)}"]

    temas = [i for i in items if i["tipo"] == "tema"]
    repasos = [i for i in items if i["tipo"] == "repaso"]
    bloque = ["", "📚 <b>Oposiciones</b>"]
    for t in temas:
        bloque.append(f"• Siguiente tema: <b>{escape(t['titulo'])}</b> ({t['detalle'].split('· ')[-1]})")
    if repasos:
        atrasados = sum(1 for r in repasos if "retraso" in r["detalle"])
        cabecera = f"• Repasos: {len(repasos)}" + (f" ({atrasados} atrasados)" if atrasados else "")
        bloque.append(cabecera)
        bloque += _lista([f"   – {escape(r['titulo'])} · {escape(r['detalle'].split(' · ', 1)[0])}" for r in repasos])
    aplazados = temario["repasos_hoy"] - len(repasos)
    if aplazados > 0:
        bloque.append(f"   <i>Hoy con límite: {aplazados} repasos más esperan a otro día</i>")
    if not temas and not repasos:
        bloque.append("• Hoy no toca tema nuevo ni repasos")
    bloque.append(
        f"Temario: {temario['estudiados']}/{temario['total']} estudiados · faltan {temario['pendientes']} · "
        f"{temario['dias_restantes']} días hasta el {fecha_corta(logica.fecha(temario['fecha_objetivo']))}"
    )
    partes += bloque

    habitos = [i for i in items if i["tipo"] == "habito"]
    if habitos:
        partes += ["", "🔁 <b>Cada día</b>"]
        partes += [f"• {escape(h['titulo'])} ({h['duracion_min']} min)" for h in habitos]

    objetivos = [i for i in items if i["tipo"] == "objetivo"]
    if objetivos:
        partes += ["", "🎯 <b>Objetivos</b>"]
        partes += [f"• {escape(o['titulo'])}: {escape(o['detalle'])}" for o in objetivos]

    tareas = [i for i in items if i["tipo"] == "tarea"]
    if tareas:
        partes += ["", f"✅ <b>Tareas</b> ({len(tareas)})"]
        partes += _lista([
            f"• {escape(t['titulo'])}" + (f" <i>({escape(t['detalle'])})</i>" if t["detalle"] else "")
            for t in tareas
        ])

    if eventos:
        partes += ["", "📅 <b>Hoy</b>"]
        partes += [_evento(e) for e in eventos]

    if web_url:
        partes += ["", f"<a href=\"{escape(web_url)}\">Abre la web</a> para elegir con qué empiezas y ver la rutina."]
    return "\n".join(partes)


def mensaje_semana(conn, dia: date) -> str:
    h = logica.historial_semana(conn, dia)
    lunes, domingo = logica.fecha(h["desde"]), logica.fecha(h["hasta"])
    t = h["totales"]
    partes = [
        f"📊 <b>Tu semana</b> · {fecha_corta(lunes)} – {fecha_corta(domingo)}",
        "",
        f"📚 Temas estudiados: <b>{t['temas']}</b>",
        f"🔁 Repasos hechos: <b>{t['repasos']}</b>",
        f"✅ Tareas hechas: <b>{t['tareas']}</b>",
    ]
    for hb in t["habitos"]:
        partes.append(f"🔁 {escape(hb['titulo'])}: <b>{hb['dias']}</b> de {hb['de']} días")
    for o in t["objetivos"]:
        partes.append(f"🎯 {escape(o['titulo'])}: <b>{o['cantidad']}</b> {escape(o['unidad'] or '')}")
    temas = [tema["titulo"] for d in h["dias"] for tema in d["temas"]]
    if temas:
        partes += ["", "Temas nuevos: " + ", ".join(escape(x) for x in temas)]
    if h["destacados"]:
        partes += ["", "⭐ <b>Destacado</b>"]
        partes += [
            f"• {DIAS[logica.fecha(d['fecha']).weekday()][:3]}: {escape(d['titulo'])}" for d in h["destacados"]
        ]
    cfg = leer_config(conn)
    temario = logica.resumen_temario(conn, dia, cfg)
    partes += [
        "",
        f"Quedan {temario['pendientes']} temas en {temario['dias_restantes']} días "
        f"(≈ {temario['temas_por_semana']} por semana) y {temario['repasos_atrasados']} repasos atrasados.",
    ]
    return "\n".join(partes)


def mensaje_recordatorio(ev: dict, minutos: int) -> str:
    texto = f"⏰ En {minutos} min: <b>{escape(ev['titulo'])}</b> a las {ev['hora_inicio']}"
    if ev.get("notas"):
        texto += f"\n{escape(ev['notas'])}"
    return texto

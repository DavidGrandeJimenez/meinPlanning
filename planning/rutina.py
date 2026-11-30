"""Rutina del día: coloca lo pendiente en los huecos que dejan el sueño, las comidas, el ocio y los eventos.

Es un reparto determinista (sin IA):
  1. Lo que hayas elegido para empezar (una actividad, o un tipo entero como "tipo:repaso").
  2. Tareas y objetivos urgentes (prioridad alta o a 3 días o menos de la entrega).
  3. Tema nuevo (lo que más concentración pide, antes de cansarte).
  4. Repasos, primero los más atrasados.
  5. Hábitos (ejercicio diario de física), objetivos y tareas restantes.
Antes de repartir nada se garantiza el ocio mínimo: si los bloques fijos de ocio no llegan
a `min_ocio`, se reserva lo que falta en el último hueco libre del día.
Cada actividad va al primer hueco libre; si no cabe entera, sigue en el siguiente.
"""
from datetime import date

MIN_TROZO = 25  # no se rellenan huecos más cortos que esto (salvo que sea lo que falta)

ORDEN_TIPO = {"tema": 0, "repaso": 1, "habito": 2, "objetivo": 3, "tarea": 4}


def a_min(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def a_hhmm(minutos: int) -> str:
    minutos = max(0, min(minutos, 1440))
    return f"{minutos // 60:02d}:{minutos % 60:02d}"


def _franja(inicio: str, fin: str) -> tuple[int, int]:
    a, b = a_min(inicio), a_min(fin)
    if b <= a:  # termina a medianoche o más tarde: se corta a las 24:00 de este día
        b = 1440
    return a, b


def jornada(cfg: dict, dia: date) -> tuple[int, int]:
    j = cfg["jornada"]["finde" if dia.weekday() >= 5 else "laborable"]
    return _franja(j["inicio"], j["fin"])


def _restar(libres: list[tuple[int, int]], a: int, b: int) -> list[tuple[int, int]]:
    resultado = []
    for x, y in libres:
        if b <= x or a >= y:
            resultado.append((x, y))
            continue
        if x < a:
            resultado.append((x, a))
        if b < y:
            resultado.append((b, y))
    return resultado


def _segmento(a: int, b: int, tipo: str, titulo: str, **extra) -> dict:
    return {"inicio": a_hhmm(a), "fin": a_hhmm(b), "ini_min": a, "fin_min": b, "tipo": tipo, "titulo": titulo, **extra}


def _clave_orden(item: dict, empezar_con: str | None):
    urgente = item["tipo"] in ("tarea", "objetivo") and item["prioridad"] >= 3
    elegido = item["clave"] == empezar_con or empezar_con == f"tipo:{item['tipo']}"
    return (
        0 if elegido else 1,
        0 if urgente else 1,
        ORDEN_TIPO.get(item["tipo"], 9),
        -item["prioridad"],
        item.get("fecha_ref") or "9999",
    )


def generar_rutina(
    items: list[dict],
    eventos: list[dict],
    cfg: dict,
    dia: date,
    desde_min: int = 0,
    empezar_con: str | None = None,
) -> dict:
    inicio, fin = jornada(cfg, dia)
    fijos: list[dict] = []
    if inicio > 0:
        fijos.append(_segmento(0, inicio, "dormir", "Dormir"))
    if fin < 1440:
        fijos.append(_segmento(fin, 1440, "dormir", "Dormir"))

    for b in cfg["bloques_fijos"]:
        if dia.weekday() in b.get("dias", range(7)):
            a, z = _franja(b["inicio"], b["fin"])
            fijos.append(_segmento(a, z, b.get("tipo", "fijo"), b["nombre"]))

    todo_el_dia = []
    for ev in eventos:
        if not ev.get("hora_inicio"):
            todo_el_dia.append(ev)
            continue
        a = a_min(ev["hora_inicio"])
        z = a_min(ev["hora_fin"]) if ev.get("hora_fin") else a + 60
        if z <= a:
            z = 1440
        if ev.get("ocupa", 1):
            fijos.append(_segmento(a, z, "evento", ev["titulo"], evento_id=ev["id"], importante=bool(ev["importante"])))
        else:
            todo_el_dia.append(ev)  # p. ej. un plan de Alicia que no te ocupa a ti

    libres = [(max(inicio, desde_min), fin)] if max(inicio, desde_min) < fin else []
    for s in fijos:
        libres = _restar(libres, s["ini_min"], s["fin_min"])

    segmentos: list[dict] = []

    # Ocio mínimo: lo que falte se reserva al final del día, en los últimos huecos libres
    falta_ocio = cfg.get("min_ocio", 0) - sum(
        s["fin_min"] - max(s["ini_min"], desde_min) for s in fijos if s["tipo"] == "ocio" and s["fin_min"] > desde_min
    )
    for idx in range(len(libres) - 1, -1, -1):
        if falta_ocio <= 0:
            break
        a, z = libres[idx]
        tomar = min(falta_ocio, z - a)
        if tomar <= 0:
            continue
        segmentos.append(_segmento(z - tomar, z, "ocio", "Ocio"))
        libres[idx] = (a, z - tomar)
        falta_ocio -= tomar

    pausa = cfg.get("min_pausa", 10)
    sin_hueco: list[dict] = []
    pendientes = sorted(
        (i for i in items if not i["hecho"] and i["duracion_min"] > 0),
        key=lambda i: _clave_orden(i, empezar_con),
    )
    for item in pendientes:
        restante = item["duracion_min"]
        partes = []
        for idx, (a, z) in enumerate(libres):
            hueco = z - a
            if hueco <= 0 or hueco < min(restante, MIN_TROZO):
                continue
            usar = min(restante, hueco)
            if 0 < restante - usar < MIN_TROZO and usar - MIN_TROZO >= MIN_TROZO:
                usar = restante - MIN_TROZO  # que el último trozo no quede ridículo
            partes.append(_segmento(a, a + usar, item["tipo"], item["titulo"], clave=item["clave"], detalle=item.get("detalle", "")))
            libres[idx] = (a + usar + pausa, z)
            restante -= usar
            if restante <= 0:
                break
        if len(partes) > 1:
            for n, p in enumerate(partes, 1):
                p["parte"] = f"{n}/{len(partes)}"
        segmentos.extend(partes)
        if restante > 0:
            sin_hueco.append({**item, "min_sin_hueco": restante})

    todos = sorted(fijos + segmentos, key=lambda s: (s["ini_min"], s["fin_min"]))
    return {
        "segmentos": todos,
        "sin_hueco": sin_hueco,
        "todo_el_dia": todo_el_dia,
        "min_libres": sum(max(0, z - a) for a, z in libres),
        "desde": a_hhmm(max(inicio, desde_min)),
    }

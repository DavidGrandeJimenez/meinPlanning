from datetime import date, timedelta

import pytest

from planning import logica, mensajes, seed_temario
from planning.db import conectar, leer_config
from planning.rutina import generar_rutina

HOY = date(2026, 11, 30)


@pytest.fixture
def conn(tmp_path):
    c = conectar(tmp_path / "t.db")
    yield c
    c.close()


@pytest.fixture
def cargada(conn):
    seed_temario.cargar(conn)
    return conn


def repaso_pendiente(conn, titulo):
    return conn.execute(
        "SELECT r.* FROM repasos r JOIN temas t ON t.id = r.tema_id WHERE t.titulo = ? AND r.hecho_fecha IS NULL",
        (titulo,),
    ).fetchone()


# ---------------------------------------------------------------- carga inicial

def test_carga_temario(cargada):
    r = logica.resumen_temario(cargada, HOY, leer_config(cargada))
    assert (r["total"], r["estudiados"], r["pendientes"]) == (49, 25, 24)
    assert r["repasos_atrasados"] == 15


def test_carga_repasos_hechos_y_pendientes(cargada):
    # LINUX: R1 23/10, R2 30/10 hechos; R3 20/11 pendiente (desde el 20/11 no hay nada hecho)
    hechos = cargada.execute(
        "SELECT n, hecho_fecha FROM repasos r JOIN temas t ON t.id = r.tema_id "
        "WHERE t.titulo = 'Linux' AND hecho_fecha IS NOT NULL ORDER BY n"
    ).fetchall()
    assert [(h["n"], h["hecho_fecha"]) for h in hechos] == [(1, "2026-10-23"), (2, "2026-10-30")]
    pend = repaso_pendiente(cargada, "Linux")
    assert (pend["n"], pend["fecha_prevista"]) == (3, "2026-11-20")
    # CONSTITUCION: R3 12/11 hecho, R4 3/12 pendiente (no atrasado)
    pend = repaso_pendiente(cargada, "Constitución")
    assert (pend["n"], pend["fecha_prevista"]) == (4, "2026-12-03")
    # Fechas de enero van a 2027
    pend = repaso_pendiente(cargada, "UML")
    assert pend["fecha_prevista"] == "2026-12-04"


def test_carga_dos_veces_no_duplica(cargada):
    with pytest.raises(SystemExit):
        seed_temario.cargar(cargada)


# ---------------------------------------------------------------- repasos

def test_repaso_siguiente_cuenta_desde_el_dia_hecho(cargada):
    pend = repaso_pendiente(cargada, "Linux")  # R3, previsto el 20/11
    logica.marcar_repaso(cargada, pend["id"], HOY)
    sig = repaso_pendiente(cargada, "Linux")
    assert sig["n"] == 4
    assert sig["fecha_prevista"] == (HOY + timedelta(days=21)).isoformat()


def test_desmarcar_repaso(cargada):
    pend = repaso_pendiente(cargada, "Linux")
    logica.marcar_repaso(cargada, pend["id"], HOY)
    logica.marcar_repaso(cargada, pend["id"], HOY, hecho=False)
    vuelta = repaso_pendiente(cargada, "Linux")
    assert (vuelta["id"], vuelta["n"]) == (pend["id"], 3)


def test_intervalos():
    assert [logica.intervalo_repaso(n) for n in (1, 2, 3, 4, 9)] == [2, 7, 21, 21, 21]


def test_estudiar_tema_crea_repaso_1(cargada):
    tema = cargada.execute("SELECT id FROM temas WHERE titulo = 'XML'").fetchone()
    logica.marcar_tema_estudiado(cargada, tema["id"], HOY)
    r = repaso_pendiente(cargada, "XML")
    assert (r["n"], r["fecha_prevista"]) == (1, "2026-12-02")
    logica.marcar_tema_estudiado(cargada, tema["id"], HOY, hecho=False)
    assert repaso_pendiente(cargada, "XML") is None


def test_no_desmarcar_tema_con_repasos_hechos(cargada):
    tema = cargada.execute("SELECT id FROM temas WHERE titulo = 'Linux'").fetchone()
    with pytest.raises(ValueError):
        logica.marcar_tema_estudiado(cargada, tema["id"], HOY, hecho=False)


# ---------------------------------------------------------------- siguiente tema

def test_siguiente_tema_sale_cada_dia_hasta_marcarlo(cargada):
    cfg = leer_config(cargada)
    for dia in (HOY, HOY + timedelta(days=1), HOY + timedelta(days=5)):
        temas = [i for i in logica.items_del_dia(cargada, dia, cfg, dia) if i["tipo"] == "tema"]
        assert [t["titulo"] for t in temas] == ["Arquitectura JEE"]
    # En días futuros (vistos desde hoy) no se planifica ningún tema
    futuros = logica.items_del_dia(cargada, HOY + timedelta(days=1), cfg, HOY)
    assert not [i for i in futuros if i["tipo"] == "tema"]


def test_al_estudiarlo_el_siguiente_sale_al_dia_siguiente(cargada):
    cfg = leer_config(cargada)
    tema = logica.siguiente_tema(cargada)
    logica.marcar_tema_estudiado(cargada, tema["id"], HOY)
    manana = HOY + timedelta(days=1)
    temas = [i for i in logica.items_del_dia(cargada, manana, cfg, manana) if i["tipo"] == "tema"]
    assert [t["titulo"] for t in temas] == ["XML"]
    marcados = [t for t in logica.temario_completo(cargada, manana, cfg) if t["es_siguiente"]]
    assert [t["titulo"] for t in marcados] == ["XML"]


def test_estudiar_uno_no_adelanta_otro_al_mismo_dia(cargada):
    cfg = leer_config(cargada)
    tema = cargada.execute("SELECT id FROM temas WHERE titulo = 'Arquitectura JEE'").fetchone()
    logica.marcar_tema_estudiado(cargada, tema["id"], HOY)
    temas_hoy = [i for i in logica.items_del_dia(cargada, HOY, cfg, HOY) if i["tipo"] == "tema"]
    assert [(t["titulo"], t["hecho"]) for t in temas_hoy] == [("Arquitectura JEE", True)]


# ---------------------------------------------------------------- tareas y objetivos

def nueva(conn, **campos):
    campos.setdefault("tipo", "tarea")
    cols = ", ".join(campos)
    cur = conn.execute(f"INSERT INTO tareas ({cols}) VALUES ({', '.join('?' * len(campos))})", list(campos.values()))
    conn.commit()
    return cur.lastrowid


def test_posponer_tareas(conn):
    tid = nueva(conn, titulo="Llamar", fecha="2026-11-27")
    nueva(conn, titulo="Hecha", fecha="2026-11-27", hecha_fecha="2026-11-27")
    assert logica.posponer_tareas(conn, HOY) == 1
    t = conn.execute("SELECT * FROM tareas WHERE id = ?", (tid,)).fetchone()
    assert (t["fecha"], t["veces_pospuesta"]) == ("2026-11-30", 3)


def test_cuota_objetivo(conn):
    oid = nueva(conn, tipo="objetivo", titulo="Física", fecha="2026-11-30", fecha_limite="2026-12-09",
                total=60, unidad="ejercicios", min_por_unidad=15)
    obj = conn.execute("SELECT * FROM tareas WHERE id = ?", (oid,)).fetchone()
    c = logica.cuota_objetivo(conn, obj, HOY, HOY)
    assert (c["cuota"], c["dias_restantes"]) == (6, 10)
    logica.marcar_tarea(conn, oid, HOY)
    c = logica.cuota_objetivo(conn, obj, HOY, HOY)
    assert (c["hecho_dia"], c["restante_total"]) == (6, 54)
    # Al día siguiente la cuota se recalcula con lo que queda
    manana = HOY + timedelta(days=1)
    assert logica.cuota_objetivo(conn, obj, manana, manana)["cuota"] == 6
    logica.registrar_progreso(conn, oid, HOY, 60)
    assert conn.execute("SELECT hecha_fecha FROM tareas WHERE id = ?", (oid,)).fetchone()[0] == "2026-11-30"


# ---------------------------------------------------------------- rutina

def test_rutina_respeta_bloques_y_eventos(cargada):
    cfg = leer_config(cargada)
    nueva(cargada, tipo="evento", titulo="Cena con Alicia", fecha="2026-11-30", hora_inicio="17:00", hora_fin="19:00")
    items = logica.items_del_dia(cargada, HOY, cfg, HOY)
    eventos = logica.eventos_del_dia(cargada, HOY)
    r = generar_rutina(items, eventos, cfg, HOY, desde_min=9 * 60)
    fijos = [s for s in r["segmentos"] if s["tipo"] in ("dormir", "comida", "ocio", "evento")]
    trabajo = [s for s in r["segmentos"] if "clave" in s]
    for t in trabajo:
        assert t["ini_min"] >= 9 * 60
        for f in fijos:
            assert t["fin_min"] <= f["ini_min"] or t["ini_min"] >= f["fin_min"], (t, f)
    assert trabajo[0]["tipo"] == "tema"
    assert r["sin_hueco"], "con 15 repasos atrasados no cabe todo"


def test_rutina_empezar_con(cargada):
    cfg = leer_config(cargada)
    items = logica.items_del_dia(cargada, HOY, cfg, HOY)
    clave = next(i["clave"] for i in items if i["titulo"] == "SQL")
    r = generar_rutina(items, [], cfg, HOY, desde_min=9 * 60, empezar_con=clave)
    primero = next(s for s in r["segmentos"] if "clave" in s)
    assert primero["clave"] == clave and primero["inicio"] == "09:00"


def test_rutina_finde_hasta_medianoche(conn):
    cfg = leer_config(conn)
    sabado = date(2026, 12, 5)
    r = generar_rutina([], [], cfg, sabado)
    dormir = [(s["inicio"], s["fin"]) for s in r["segmentos"] if s["tipo"] == "dormir"]
    assert dormir == [("00:00", "09:00")]  # la jornada acaba a medianoche
    comidas = [(s["titulo"], s["inicio"], s["fin"]) for s in r["segmentos"] if s["tipo"] == "comida"]
    assert comidas == [("Comida", "14:30", "16:00"), ("Cena", "21:30", "22:30")]


# ---------------------------------------------------------------- historial y mensajes

def test_historial_y_mensajes(cargada):
    nueva(cargada, tipo="evento", titulo="Vacuna gripe", fecha="2026-12-01", hora_inicio="10:00", importante=1)
    nueva(cargada, titulo="Entregar práctica", fecha="2026-11-30", hecha_fecha="2026-11-30")
    pend = repaso_pendiente(cargada, "Linux")
    logica.marcar_repaso(cargada, pend["id"], HOY)
    h = logica.historial_semana(cargada, date(2026, 12, 2))
    assert h["desde"] == "2026-11-30"
    assert h["totales"]["repasos"] == 1 and h["totales"]["tareas"] == 1
    assert [d["titulo"] for d in h["destacados"]] == ["Vacuna gripe"]
    texto = mensajes.mensaje_manana(cargada, HOY, "https://ejemplo")
    assert "Arquitectura JEE" in texto and "Repasos: 14" in texto
    assert "Vacuna gripe" in mensajes.mensaje_semana(cargada, HOY)


def test_calendario(cargada):
    cal = logica.calendario(cargada, HOY, HOY + timedelta(days=3), hoy_=HOY)
    assert len(cal["2026-11-30"]["repasos"]) == 15
    assert cal["2026-11-30"]["temas"] == [{"titulo": "Arquitectura JEE", "hecho": False}]
    assert cal["2026-12-01"]["temas"] == []
    assert cal["2026-12-03"]["repasos"][0]["titulo"] == "Constitución"


# ---------------------------------------------------------------- excepciones, hábitos y ocio

def test_limite_de_repasos_del_dia(cargada):
    cfg = leer_config(cargada)
    logica.guardar_ajustes_dia(cargada, HOY, max_repasos=1)
    repasos = [i for i in logica.items_del_dia(cargada, HOY, cfg, HOY) if i["tipo"] == "repaso"]
    assert [r["titulo"] for r in repasos] == ["Linux"]  # el más atrasado
    logica.marcar_item(cargada, repasos[0]["clave"], HOY)
    repasos = [i for i in logica.items_del_dia(cargada, HOY, cfg, HOY) if i["tipo"] == "repaso"]
    assert [(r["titulo"], r["hecho"]) for r in repasos] == [("Linux", True)]
    assert "14 repasos más esperan" in mensajes.mensaje_manana(cargada, HOY)
    # Al día siguiente no hay límite
    manana = HOY + timedelta(days=1)
    assert len([i for i in logica.items_del_dia(cargada, manana, cfg, manana) if i["tipo"] == "repaso"]) == 14


def test_habito_fisica_diario(cargada):
    cfg = leer_config(cargada)
    fisica = [i for i in logica.items_del_dia(cargada, HOY, cfg, HOY) if i["tipo"] == "habito"]
    assert [(f["titulo"], f["duracion_min"], f["hecho"]) for f in fisica] == [("Ejercicio de física", 60, False)]
    logica.marcar_item(cargada, fisica[0]["clave"], HOY)
    assert [i["hecho"] for i in logica.items_del_dia(cargada, HOY, cfg, HOY) if i["tipo"] == "habito"] == [True]
    manana = HOY + timedelta(days=1)
    assert not any(i["hecho"] for i in logica.items_del_dia(cargada, manana, cfg, manana) if i["tipo"] == "habito")
    semana = logica.historial_semana(cargada, HOY)["totales"]["habitos"]
    assert semana == [{"titulo": "Ejercicio de física", "dias": 1, "de": 7}]
    assert "Ejercicio de física: <b>1</b> de 7 días" in mensajes.mensaje_semana(cargada, HOY)


def test_rutina_garantiza_ocio_minimo_y_mete_fisica(cargada):
    cfg = leer_config(cargada)
    logica.guardar_ajustes_dia(cargada, HOY, max_repasos=1)
    items = logica.items_del_dia(cargada, HOY, cfg, HOY)
    r = generar_rutina(items, [], cfg, HOY)
    ocio = sum(s["fin_min"] - s["ini_min"] for s in r["segmentos"] if s["tipo"] == "ocio")
    assert ocio >= 120
    tipos = [s["tipo"] for s in r["segmentos"] if "clave" in s]
    assert tipos == ["tema", "repaso", "habito"]
    assert not r["sin_hueco"]


def test_ocio_minimo_cuando_ya_es_tarde(conn):
    cfg = leer_config(conn)
    r = generar_rutina([], [], cfg, HOY, desde_min=23 * 60)
    ocio = sum(s["fin_min"] - s["ini_min"] for s in r["segmentos"] if s["tipo"] == "ocio")
    assert ocio <= 120 + 90  # no inventa horas que no hay


def test_empezar_con_todos_los_repasos(cargada):
    cfg = leer_config(cargada)
    items = logica.items_del_dia(cargada, HOY, cfg, HOY)
    r = generar_rutina(items, [], cfg, HOY, desde_min=9 * 60, empezar_con="tipo:repaso")
    tipos = [s["tipo"] for s in r["segmentos"] if "clave" in s][:3]
    assert tipos == ["repaso", "repaso", "repaso"]


def test_ningun_trozo_menor_de_25_min(conn):
    cfg = leer_config(conn)
    item = {"clave": "tarea:1", "tipo": "tarea", "titulo": "X", "duracion_min": 120, "hecho": False, "prioridad": 2}
    r = generar_rutina([item], [], cfg, HOY, desde_min=12 * 60 + 40)  # hueco de 110 min hasta la comida
    trozos = [s["fin_min"] - s["ini_min"] for s in r["segmentos"] if "clave" in s]
    assert sum(trozos) == 120 and min(trozos) >= 25

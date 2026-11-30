from datetime import date, datetime

import pytest
from fastapi.testclient import TestClient

from planning import logica, seed_temario
from planning.db import conectar

AHORA = datetime(2026, 11, 30, 9, 2, tzinfo=logica.ZONA)


@pytest.fixture
def cliente(tmp_path, monkeypatch):
    monkeypatch.setenv("PLANNING_DB", str(tmp_path / "api.db"))
    monkeypatch.setattr(logica, "ahora", lambda: AHORA)
    monkeypatch.setattr(logica, "hoy", lambda: AHORA.date())
    c = conectar()
    seed_temario.cargar(c)
    c.close()
    import api.main as m
    monkeypatch.setattr(m, "API_KEY", "secreta")
    with TestClient(m.app, headers={"X-Api-Key": "secreta"}) as tc:
        yield tc


def test_clave_obligatoria(cliente):
    assert cliente.get("/api/hoy", headers={"X-Api-Key": "mala"}).status_code == 401
    assert cliente.get("/api/salud", headers={"X-Api-Key": ""}).status_code == 200


def test_hoy(cliente):
    r = cliente.get("/api/hoy").json()
    assert r["fecha"] == "2026-11-30" and r["es_hoy"]
    assert r["rutina"]["desde"] == "09:05"
    assert r["temario"]["pendientes"] == 24


def test_flujo_tarea(cliente):
    r = cliente.post("/api/tareas", json={"tipo": "tarea", "titulo": "Comprar regalo", "fecha": "2026-11-30", "duracion_min": 45})
    assert r.status_code == 201
    tid = r.json()["id"]
    assert any(i["clave"] == f"tarea:{tid}" for i in cliente.get("/api/hoy").json()["items"])
    assert cliente.put("/api/dias/2026-11-30/empezar", json={"clave": f"tarea:{tid}"}).status_code == 200
    rutina = cliente.get("/api/hoy").json()["rutina"]["segmentos"]
    assert next(s for s in rutina if "clave" in s)["clave"] == f"tarea:{tid}"
    assert cliente.post("/api/marcar", json={"clave": f"tarea:{tid}"}).status_code == 200
    assert cliente.get(f"/api/tareas/{tid}").json()["hecha_fecha"] == "2026-11-30"
    editada = {"tipo": "tarea", "titulo": "Comprar regalo Alicia", "fecha": "2026-12-02"}
    assert cliente.put(f"/api/tareas/{tid}", json=editada).json()["titulo"] == "Comprar regalo Alicia"
    assert cliente.delete(f"/api/tareas/{tid}").status_code == 204
    assert cliente.get(f"/api/tareas/{tid}").status_code == 404


def test_validaciones(cliente):
    assert cliente.post("/api/tareas", json={"tipo": "objetivo", "titulo": "Física"}).status_code == 422
    assert cliente.post("/api/tareas", json={"tipo": "evento", "titulo": "X", "fecha": "2026-12-01", "hora_inicio": "25:00"}).status_code == 422
    assert cliente.post("/api/marcar", json={"clave": "nada:1"}).status_code == 404
    assert cliente.put("/api/config", json={"inventada": 1}).status_code == 422


def test_objetivo_y_progreso(cliente):
    r = cliente.post("/api/tareas", json={
        "tipo": "objetivo", "titulo": "Ejercicios física", "categoria": "fisica",
        "fecha_limite": "2026-12-09", "total": 60, "unidad": "ejercicios", "min_por_unidad": 15,
    }).json()
    assert r["cuota_hoy"]["cuota"] == 6
    r = cliente.post(f"/api/objetivos/{r['id']}/progreso", json={"cantidad": 4}).json()
    assert r["cuota_hoy"]["hecho_dia"] == 4


def test_temario_calendario_semana_config(cliente):
    t = cliente.get("/api/temario").json()
    assert len(t["temas"]) == 49
    assert cliente.get("/api/calendario", params={"desde": "2026-11-30", "hasta": "2026-12-31"}).status_code == 200
    assert cliente.get("/api/calendario", params={"desde": "2026-11-30", "hasta": "2027-03-31"}).status_code == 422
    assert cliente.get("/api/semana").json()["desde"] == "2026-11-30"
    cfg = cliente.put("/api/config", json={"min_repaso": 30}).json()
    assert cfg["min_repaso"] == 30
    assert "_ultimo_manana" not in cfg


def test_habito_y_limite_por_api(cliente):
    r = cliente.post("/api/tareas", json={"tipo": "habito", "titulo": "Leer", "dias_semana": [0, 2, 4]})
    assert r.status_code == 201 and r.json()["dias_semana"] == [0, 2, 4] and r.json()["duracion_min"] == 60
    assert cliente.post("/api/tareas", json={"tipo": "habito", "titulo": "X", "dias_semana": [7]}).status_code == 422
    assert cliente.put("/api/dias/2026-11-30/limite-repasos", json={"max_repasos": 1}).status_code == 200
    hoy = cliente.get("/api/hoy").json()
    assert hoy["max_repasos"] == 1
    assert len([i for i in hoy["items"] if i["tipo"] == "repaso"]) == 1
    assert {i["titulo"] for i in hoy["items"] if i["tipo"] == "habito"} == {"Ejercicio de física", "Leer"}


def test_sin_api_key_no_responde(cliente, monkeypatch):
    import api.main as m
    monkeypatch.setattr(m, "API_KEY", "")
    monkeypatch.setattr(m, "SIN_CLAVE", False)
    assert cliente.get("/api/hoy").status_code == 503
    monkeypatch.setattr(m, "SIN_CLAVE", True)
    assert cliente.get("/api/hoy", headers={"X-Api-Key": ""}).status_code == 200


def test_documentacion_oculta_en_produccion(cliente):
    assert cliente.get("/api/docs").status_code == 404
    assert cliente.get("/api/openapi.json").status_code == 404

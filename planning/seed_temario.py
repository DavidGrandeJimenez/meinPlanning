"""Carga inicial: temario de las oposiciones, repasos ya hechos y hábitos diarios.

Uso (una sola vez, con la base de datos vacía):
    python -m planning.seed_temario
"""
import sys
from datetime import date, timedelta

from .db import conectar
from .logica import intervalo_repaso

# Bloque, número de tema y título, en el orden en que se estudian
TEMARIO = """
2	1	INFORMATICA BASICA
3	5	JAVA
4	7	MODELO TCP/IP
1	1	CONSTITUCION
2	4	SISTEMAS OPERATIVOS
2	2	PERIFERICOS
3	7	HTML
3	7	CSS
1	2	LAS CORTES
1	3	GOBIERNO
1	4	TREBEP
2	4	LINUX
3	1	ENTIDAD RELACION - DFD
3	1	DISEÑO BBDD
3	3	SQL
1	4	LEY DE TRANSPARENCIA
1	4	AGENDA 2030 Y ODS
2	3	EEDD Y ALGORITMOS
3	4	UML
3	6	SERVICIOS WEB
4	3	CORREO ELECTRONICO
4	1	ADMON SSOO
1	5	IGUALDAD Y DEPENDEN
4	9	SEGURIDAD EN REDES
4	3	VIRTUALIZACION
3	5	ARQUITECTURA JEE
3	7	XML
1	6	AGENDA DIGITAL 2026
1	6	SOCIEDAD INFORMACION
2	4	WINDOWS Y MOVILES
3	4	PATRONES
4	4	ADMON REDES
4	8	INTERNET HTTP(S)
1	7	PROTECCION DE DATOS
4	10	REDES LAN
3	7	SCRIPT FRONT
3	7	SCRIPT BACK
3	5	.NET
1	8	ACCESO ELECTRONICO
1	9	INSTRUMENTOS ACCESO
2	5	NOSQL
3	9	METODOLOGIA Y VERSION
4	6	REDES CONMUTACION
4	6	REDES MOVILES Y WIFI
1	9	SERVICIOS COMUNES
3	8	ACCESIBILIDAD
4	2	ADMON BBDD
4	5	SEGURIDAD SI Y CPD
4	3	MICROSERVICIOS
"""

# Título, fecha de estudio y fechas previstas de los repasos 1 a 4 (día/mes)
REPASOS = """
INFORMATICA BASICA	5/10	7/10	14/10	4/11	25/11
JAVA	6/10	8/10	15/10	5/11	26/11
MODELO TCP/IP	6/10	9/10	16/10	6/11	27/11
CONSTITUCION	13/10	15/10	22/10	12/11	3/12
SISTEMAS OPERATIVOS	14/10	16/10	23/10	13/11	4/12
PERIFERICOS	15/10	17/10	24/10	14/11	5/12
HTML	16/10	18/10	25/10	15/11	6/12
CSS	19/10	21/10	28/10	18/11	9/12
LAS CORTES	20/10	22/10	29/10	19/11	10/12
GOBIERNO	20/10	22/10	29/10	19/11	10/12
TREBEP	20/10	22/10	29/10	19/11	10/12
LINUX	21/10	23/10	30/10	20/11	11/12
ENTIDAD RELACION - DFD	22/10	24/10	31/10	21/11	12/12
DISEÑO BBDD	25/10	27/10	3/11	24/11	15/12
SQL	27/10	29/10	5/11	26/11	17/12
LEY DE TRANSPARENCIA	28/10	30/10	6/11	27/11	18/12
AGENDA 2030 Y ODS	28/10	30/10	6/11	27/11	18/12
EEDD Y ALGORITMOS	16/11	18/11	25/11	16/12	6/01
UML	4/11	6/11	13/11	4/12	25/12
SERVICIOS WEB	13/11	15/11	22/11	13/12	3/01
CORREO ELECTRONICO	3/11	5/11	12/11	3/12	24/12
ADMON SSOO	29/10	31/10	7/11	28/11	19/12
IGUALDAD Y DEPENDEN	16/11	18/11	25/11	16/12	6/01
SEGURIDAD EN REDES	19/11	21/11	28/11	19/12	9/01
VIRTUALIZACION	19/11	21/11	28/11	19/12	9/01
"""

# Cómo se muestra cada título (el original va en mayúsculas)
NOMBRES = {
    "INFORMATICA BASICA": "Informática básica",
    "JAVA": "Java",
    "MODELO TCP/IP": "Modelo TCP/IP",
    "CONSTITUCION": "Constitución",
    "SISTEMAS OPERATIVOS": "Sistemas operativos",
    "PERIFERICOS": "Periféricos",
    "LAS CORTES": "Las Cortes",
    "GOBIERNO": "Gobierno",
    "LINUX": "Linux",
    "ENTIDAD RELACION - DFD": "Entidad-relación y DFD",
    "DISEÑO BBDD": "Diseño de BBDD",
    "LEY DE TRANSPARENCIA": "Ley de Transparencia",
    "AGENDA 2030 Y ODS": "Agenda 2030 y ODS",
    "EEDD Y ALGORITMOS": "EEDD y algoritmos",
    "SERVICIOS WEB": "Servicios web",
    "CORREO ELECTRONICO": "Correo electrónico",
    "ADMON SSOO": "Administración de SSOO",
    "IGUALDAD Y DEPENDEN": "Igualdad y dependencia",
    "SEGURIDAD EN REDES": "Seguridad en redes",
    "VIRTUALIZACION": "Virtualización",
    "ARQUITECTURA JEE": "Arquitectura JEE",
    "AGENDA DIGITAL 2026": "Agenda Digital 2026",
    "SOCIEDAD INFORMACION": "Sociedad de la información",
    "WINDOWS Y MOVILES": "Windows y móviles",
    "PATRONES": "Patrones",
    "ADMON REDES": "Administración de redes",
    "INTERNET HTTP(S)": "Internet y HTTP(S)",
    "PROTECCION DE DATOS": "Protección de datos",
    "REDES LAN": "Redes LAN",
    "SCRIPT FRONT": "Scripts de front-end",
    "SCRIPT BACK": "Scripts de back-end",
    "ACCESO ELECTRONICO": "Acceso electrónico",
    "INSTRUMENTOS ACCESO": "Instrumentos de acceso",
    "NOSQL": "NoSQL",
    "METODOLOGIA Y VERSION": "Metodología y versiones",
    "REDES CONMUTACION": "Redes de conmutación",
    "REDES MOVILES Y WIFI": "Redes móviles y wifi",
    "SERVICIOS COMUNES": "Servicios comunes",
    "ACCESIBILIDAD": "Accesibilidad",
    "ADMON BBDD": "Administración de BBDD",
    "SEGURIDAD SI Y CPD": "Seguridad de SI y CPD",
    "MICROSERVICIOS": "Microservicios",
}

# Los repasos previstos desde este día en adelante NO están hechos
PENDIENTES_DESDE = date(2026, 11, 20)


def _fecha(dm: str) -> date:
    """Las fechas del temario van de octubre de 2026 a enero de 2027."""
    d, m = (int(x) for x in dm.split("/"))
    return date(2026 if m >= 9 else 2027, m, d)


def _filas(texto: str) -> list[list[str]]:
    return [[c.strip() for c in linea.split("\t")] for linea in texto.strip().splitlines() if linea.strip()]


def cargar(conn) -> None:
    if conn.execute("SELECT COUNT(*) FROM temas").fetchone()[0]:
        sys.exit("La tabla de temas ya tiene datos: no se carga nada.")

    ids = {}
    for orden, (bloque, numero, titulo) in enumerate(_filas(TEMARIO), 1):
        cur = conn.execute(
            "INSERT INTO temas (orden, bloque, numero, titulo) VALUES (?, ?, ?, ?)",
            (orden, int(bloque), int(numero), NOMBRES.get(titulo, titulo)),
        )
        ids[titulo] = cur.lastrowid

    for titulo, estudiado, *previstos in _filas(REPASOS):
        tema_id = ids[titulo]
        conn.execute("UPDATE temas SET estudiado_fecha = ? WHERE id = ?", (_fecha(estudiado).isoformat(), tema_id))
        ultimo_hecho = _fecha(estudiado)
        n = 0
        for n, prevista in enumerate((_fecha(p) for p in previstos), 1):
            if prevista >= PENDIENTES_DESDE:
                # Primer repaso sin hacer: queda pendiente (atrasado si ya pasó). Los siguientes
                # se programarán al hacerlo, contando desde el día en que se haga.
                conn.execute(
                    "INSERT INTO repasos (tema_id, n, fecha_prevista) VALUES (?, ?, ?)",
                    (tema_id, n, prevista.isoformat()),
                )
                break
            conn.execute(
                "INSERT INTO repasos (tema_id, n, fecha_prevista, hecho_fecha) VALUES (?, ?, ?, ?)",
                (tema_id, n, prevista.isoformat(), prevista.isoformat()),
            )
            ultimo_hecho = prevista
        else:
            siguiente = n + 1
            conn.execute(
                "INSERT INTO repasos (tema_id, n, fecha_prevista) VALUES (?, ?, ?)",
                (tema_id, siguiente, (ultimo_hecho + timedelta(days=intervalo_repaso(siguiente))).isoformat()),
            )
    conn.commit()
    cargar_habitos(conn)


HABITOS = [
    # título, categoría, minutos (todos los días)
    ("Ejercicio de física", "física", 60),
]


def cargar_habitos(conn) -> None:
    for titulo, categoria, minutos in HABITOS:
        existe = conn.execute("SELECT 1 FROM tareas WHERE tipo = 'habito' AND titulo = ?", (titulo,)).fetchone()
        if not existe:
            conn.execute(
                "INSERT INTO tareas (tipo, titulo, categoria, duracion_min, dias_semana) VALUES ('habito', ?, ?, ?, ?)",
                (titulo, categoria, minutos, "[0, 1, 2, 3, 4, 5, 6]"),
            )
    conn.commit()


if __name__ == "__main__":
    conexion = conectar()
    cargar(conexion)
    total = conexion.execute("SELECT COUNT(*) FROM temas").fetchone()[0]
    estudiados = conexion.execute("SELECT COUNT(*) FROM temas WHERE estudiado_fecha IS NOT NULL").fetchone()[0]
    print(f"Cargados {total} temas ({estudiados} ya estudiados).")

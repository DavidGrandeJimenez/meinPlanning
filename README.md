# Mein Planning

Planificador personal: oposiciones (temario y repasos espaciados), objetivos con fecha límite
(trabajos de la uni, ejercicios de física), tareas, eventos (quedadas, citas, planes de Alicia)
y una rutina diaria de 24 h generada a partir de todo eso.

```
Móvil / PC ──► mein-planning.pages.dev ──► Tailscale Funnel ──► Raspberry Pi
               (web + Access por email)                          ├─ API (FastAPI) ──┐
                                                                     └─ Bot Telegram ───┴─► SQLite
```

- **API** (`api/`): la única puerta a la base de datos. Escucha solo en `127.0.0.1:8000`.
- **Bot** (`bot/`): solo informa (las acciones se hacen en la web). Mensaje de la mañana, aviso
  antes de cada evento con hora y resumen de la semana el domingo, con copia de la base de datos.
- **Lógica** (`planning/`): reglas compartidas por la API y el bot. No usa IA.
- **Web** (`web/`): React + Vite en Cloudflare Pages, instalable en Android como app. Pantallas: Hoy
  (esfera de 24 h y rutina), Calendario, Tareas, Temario, Semana (historial) y Ajustes.

## Reglas

| Qué | Cómo funciona |
|---|---|
| Repasos | Estudio → R1 a los 2 días → R2 a los 7 → R3 a los 21 → y luego cada 21 días, sin fin. El siguiente repaso cuenta desde el día en que **haces** el anterior, no desde el previsto. Los atrasados salen hoy. |
| Temas nuevos | Cada día sale el siguiente tema sin estudiar, en el orden del temario, hasta que lo marques como estudiado. Al marcarlo se programa su repaso 1. El resumen indica cuántos faltan y el ritmo necesario para acabar el 15/01/2027. |
| Tareas | Tienen un día. Si no se hacen, pasan al día siguiente y se cuenta cuántos días llevan pospuestas. |
| Objetivos | Cantidad total y fecha límite (10 h de un trabajo de la uni…). La cuota de cada día es lo que queda entre los días que faltan. |
| Hábitos | Se repiten los días de la semana indicados y se marcan cada día (p. ej. ejercicio de física, 1 h diaria). No se posponen. |
| Límite de repasos | Excepción para un día concreto: como mucho N repasos, los más atrasados. Los demás siguen pendientes para los días siguientes. |
| Eventos | Fecha, hora opcional y fecha de fin opcional (para varios días). Si "ocupa" está desmarcado (p. ej. un plan de Alicia sin ti), sale en el calendario pero no bloquea la rutina. Los marcados como ⭐ importantes destacan en el historial. |
| Rutina | Fuera de la jornada es "Dormir"; las comidas, el ocio y los eventos se respetan. Siempre hay al menos 2 h de ocio: si los bloques fijos no llegan, se reserva lo que falta al final del día. Orden: lo que elijas para empezar → urgente → tema nuevo → repasos (más atrasados primero) → objetivos → tareas. Lo que no cabe sale aparte. |

Todo lo configurable (jornada, comidas, ocio, duraciones, hora del mensaje, fecha objetivo)
se cambia en la pantalla Ajustes de la web.

## Desarrollo en el PC

```bash
python -m venv venv
venv/Scripts/python -m pip install -r requirements-dev.txt
venv/Scripts/python -m pytest
venv/Scripts/python -m planning.seed_temario          # crea data/planning.db con el temario
# En desarrollo la API funciona sin clave y con documentación en http://127.0.0.1:8000/api/docs
PLANNING_SIN_CLAVE=1 venv/Scripts/python -m uvicorn api.main:app --reload

cd web
npm install
npm run dev        # http://localhost:5173, /api va a la API local
```

Diseño de la web: una hoja cuadriculada marcada con fosforitos. Cada tipo de actividad tiene su color
(tema nuevo amarillo, repasos rosa, tareas y física azul, objetivos naranja, eventos violeta, ocio verde),
con una paleta validada para daltonismo en modo claro y oscuro. Tipografía: Recursive (variante casual
para títulos).

## Instalación en la Raspberry Pi (una sola vez)

```bash
cd ~/projects
git clone git@github.com:DavidGrandeJimenez/meinPlanning.git mein-planning
cd mein-planning
python3 -m venv venv
venv/bin/python -m pip install -r requirements.txt
cp .env.example .env && nano .env      # rellenar
chmod 600 .env
venv/bin/python -m planning.seed_temario   # temario, repasos y ejercicio diario de física

sudo cp deploy/*.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now mein-planning-api mein-planning-bot
curl http://127.0.0.1:8000/api/salud
```

Para que los avisos de caída lleven las últimas líneas del log: `sudo usermod -aG systemd-journal daviduser`.

### Limitar los repasos de un día desde la Pi (sin la web)

En la web está en Hoy → *Ajustar este día*. Desde la Pi:

```bash
source .env
curl -s -X PUT http://127.0.0.1:8000/api/dias/$(date +%F)/limite-repasos   -H "X-Api-Key: $API_KEY" -H "Content-Type: application/json" -d '{"max_repasos": 1}'
```

## Actualizar el código

```bash
ssh -t daviduser@<ip-pi> ~/projects/mein-planning/deploy/deploy.sh
```

## Actualización automática

Cada 5 minutos la Pi mira si hay commits nuevos en GitHub. Si los hay, los baja, instala dependencias, reinicia
`mein-planning-api` y `mein-planning-bot` y comprueba que funciona (la API debe responder). Te avisa por Telegram de cada actualización. Si algo falla, vuelve a
la versión anterior, te avisa y no reintenta ese commit hasta que subas otro. Sin cambios, no hace nada.

Activarla, una sola vez, en la Pi:

```bash
cd ~/projects/mein-planning
git pull --ff-only && chmod +x deploy/*.sh
# Reiniciar los servicios sin contraseña (solo eso). visudo -c comprueba que la regla es válida.
sudo install -m 440 deploy/sudoers-actualizar /etc/sudoers.d/mein-planning-actualizar && sudo visudo -c
sudo cp deploy/mein-planning-actualizar.service deploy/mein-planning-actualizar.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now mein-planning-actualizar.timer
```

Comprobar: `systemctl list-timers mein-planning-actualizar.timer` y `journalctl -u mein-planning-actualizar -n 30`.
Necesita que `git fetch` funcione sin pedir nada: la clave SSH de la Pi para GitHub no puede tener contraseña.
Lo que no se actualiza solo: cambios en los ficheros `.service` o `.timer` (hay que volver a copiarlos) y el `.env`.
`deploy/deploy.sh` sigue sirviendo para actualizar a mano.

## Publicar la web (una sola vez)

Guía paso a paso (Tailscale Funnel, Cloudflare Pages, Access y secretos): [docs/despliegue.md](docs/despliegue.md).

Pruebas de la función de Pages que reenvía a la Pi: `cd web && npm test`.

## Avisos que llegan por Telegram

| Aviso | Cuándo |
|---|---|
| ☀️ Lo de hoy | Cada mañana a la hora configurada (si la Pi estaba apagada, hasta 3 h después) |
| ⏰ Evento | X minutos antes de cada evento con hora (60 por defecto) |
| 📊 Tu semana + 💾 copia | Domingo a la hora configurada |
| ✅ Bot arrancado | Cada vez que arranca el bot |

Comandos: `/hoy`, `/semana`, `/copia` y `/help` (también salen en el botón "/" del chat).
| ⚠️ / ⛔ | La API o el bot se caen / systemd deja de reintentar |

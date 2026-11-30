# Mein Planning

Planificador personal: oposiciones (temario y repasos espaciados), objetivos con fecha límite
(trabajos de la uni, ejercicios de física), tareas, eventos (quedadas, citas, planes de Alicia)
y una rutina diaria de 24 h generada a partir de todo eso.

```
Móvil / PC ──► Cloudflare Pages (web, PWA) ──► Cloudflare Tunnel ──► Raspberry Pi
                                                                     ├─ API (FastAPI) ──┐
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
venv/Scripts/python -m uvicorn api.main:app --reload  # documentación en http://127.0.0.1:8000/api/docs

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

## Cloudflare (una sola vez)

1. **Dominio**: añádelo a Cloudflare.
2. **Túnel** (Zero Trust → Networks → Tunnels → Create tunnel, tipo *Cloudflared*): copia el comando de
   instalación para Debian ARM64 y ejecútalo en la Pi; se instala como servicio. En *Public hostname*:
   `api.<tu-dominio>` → `HTTP` → `127.0.0.1:8000`.
3. **Access para la API** (Zero Trust → Access → Applications → Self-hosted, `api.<tu-dominio>`):
   crea un *Service token* (Access → Service credentials) y una política con acción **Service Auth** que
   lo incluya. Solo la web (con ese token) podrá llamar a la API.
4. **Web** (Workers & Pages → Create → Pages → conectar el repositorio `meinPlanning`):
   - Framework: ninguno. Directorio raíz: `web`. Comando: `npm run build`. Salida: `dist`.
   - Variables (Settings → Variables and secrets, como *Secret*): `API_ORIGIN` = `https://api.<tu-dominio>`,
     `API_KEY` (la del `.env` de la Pi), `CF_ACCESS_CLIENT_ID` y `CF_ACCESS_CLIENT_SECRET` (las del service token).
   - Dominio propio: `planning.<tu-dominio>`.
   - La web llama a `/api/...` en su propio dominio; la función `web/functions/api/[[path]].js` lo reenvía
     al túnel con las claves, así el navegador no ve ninguna.
5. **Access para la web** (Self-hosted, `planning.<tu-dominio>`): política *Allow* con tu email. Cada cierto
   tiempo te pedirá un código que llega a ese correo.
6. Pon `WEB_URL=https://planning.<tu-dominio>` en el `.env` de la Pi y reinicia el bot.

### Instalarla en el móvil Android

Abre `https://planning.<tu-dominio>` en Chrome, entra con tu email y en el menú ⋮ elige
**Instalar aplicación**. Sin conexión con la Pi se ve la última copia guardada (solo lectura).
Si no aparece la opción de instalar, crea en Access otra aplicación para `planning.<tu-dominio>/manifest.webmanifest`
y `planning.<tu-dominio>/iconos` con una política *Bypass* (son solo el nombre y los iconos).

## Avisos que llegan por Telegram

| Aviso | Cuándo |
|---|---|
| ☀️ Lo de hoy | Cada mañana a la hora configurada (si la Pi estaba apagada, hasta 3 h después) |
| ⏰ Evento | X minutos antes de cada evento con hora (60 por defecto) |
| 📊 Tu semana + 💾 copia | Domingo a la hora configurada |
| ✅ Bot arrancado | Cada vez que arranca el bot |
| ⚠️ / ⛔ | La API o el bot se caen / systemd deja de reintentar |

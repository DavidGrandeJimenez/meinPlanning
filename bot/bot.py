"""Bot de Telegram de Mein Planning: solo informa (las acciones se hacen en la web).

- Mensaje de la mañana con lo que toca hoy (hora configurable desde la web).
- Resumen de la semana el domingo por la noche, con una copia de la base de datos.
- Aviso antes de cada evento con hora.
- Comandos: /hoy, /semana, /copia.
Solo responde a ADMIN_CHAT_ID.
"""
import logging
import os
import sqlite3
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

from dotenv import load_dotenv
from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import Application, CommandHandler, ContextTypes, filters

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from planning import logica, mensajes  # noqa: E402
from planning.db import conectar, guardar_estado, leer_config, leer_estado, ruta_bd  # noqa: E402

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN = os.getenv("ADMIN_CHAT_ID")
WEB_URL = os.getenv("WEB_URL", "")
if not BOT_TOKEN or not ADMIN:
    sys.exit("Faltan BOT_TOKEN o ADMIN_CHAT_ID en el .env")
ADMIN_CHAT_ID = int(ADMIN)

# Si el bot estaba apagado a la hora del mensaje, lo manda igual si no han pasado más de estas horas
MARGEN_RETRASO = timedelta(hours=3)

logging.basicConfig(format="%(asctime)s %(levelname)s %(name)s: %(message)s", level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("mein-planning-bot")

solo_admin = filters.Chat(chat_id=ADMIN_CHAT_ID)


async def enviar(ctx: ContextTypes.DEFAULT_TYPE, texto: str) -> None:
    await ctx.bot.send_message(ADMIN_CHAT_ID, texto, parse_mode=ParseMode.HTML, disable_web_page_preview=True)


async def enviar_copia(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Copia consistente del SQLite (API de backup) enviada como documento: copia fuera de la Pi."""
    hoy = logica.hoy().isoformat()
    with tempfile.TemporaryDirectory() as carpeta:
        destino = Path(carpeta) / f"mein-planning-{hoy}.db"
        origen = sqlite3.connect(ruta_bd())
        copia = sqlite3.connect(destino)
        try:
            origen.backup(copia)
        finally:
            copia.close()
            origen.close()
        with destino.open("rb") as f:
            await ctx.bot.send_document(ADMIN_CHAT_ID, f, filename=destino.name, caption="💾 Copia de seguridad semanal")


def _toca(ahora: datetime, hora: str) -> bool:
    h, m = (int(x) for x in hora.split(":"))
    programado = ahora.replace(hour=h, minute=m, second=0, microsecond=0)
    return programado <= ahora <= programado + MARGEN_RETRASO


async def cada_minuto(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    ahora = logica.ahora()
    hoy = ahora.date()
    conn = conectar(crear=False)
    try:
        cfg = leer_config(conn)

        if _toca(ahora, cfg["hora_mensaje_manana"]) and leer_estado(conn, "ultimo_manana") != hoy.isoformat():
            guardar_estado(conn, "ultimo_manana", hoy.isoformat())
            await enviar(ctx, mensajes.mensaje_manana(conn, hoy, WEB_URL))

        if (
            hoy.weekday() == 6
            and _toca(ahora, cfg["hora_resumen_semanal"])
            and leer_estado(conn, "ultimo_semanal") != hoy.isoformat()
        ):
            guardar_estado(conn, "ultimo_semanal", hoy.isoformat())
            await enviar(ctx, mensajes.mensaje_semana(conn, hoy))
            await enviar_copia(ctx)

        aviso = cfg["min_aviso_evento"]
        for ev in logica.eventos_del_dia(conn, hoy):
            if ev["recordado"] or not ev["hora_inicio"] or ev["fecha"] != hoy.isoformat():
                continue
            h, m = (int(x) for x in ev["hora_inicio"].split(":"))
            faltan = (h * 60 + m) - (ahora.hour * 60 + ahora.minute)
            if 0 <= faltan <= aviso:
                conn.execute("UPDATE tareas SET recordado = 1 WHERE id = ?", (ev["id"],))
                conn.commit()
                await enviar(ctx, mensajes.mensaje_recordatorio(ev, faltan))
    except Exception:
        log.exception("Error en la tarea periódica")
    finally:
        conn.close()


async def cmd_hoy(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    conn = conectar(crear=False)
    try:
        await enviar(ctx, mensajes.mensaje_manana(conn, logica.hoy(), WEB_URL))
    finally:
        conn.close()


async def cmd_semana(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    conn = conectar(crear=False)
    try:
        await enviar(ctx, mensajes.mensaje_semana(conn, logica.hoy()))
    finally:
        conn.close()


async def cmd_copia(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    await enviar_copia(ctx)


async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    await enviar(
        ctx,
        "Hola 👋 Cada mañana te mando lo que toca hoy y el domingo el resumen de la semana.\n"
        "/hoy · lo de hoy\n/semana · resumen de esta semana\n/copia · copia de la base de datos"
        + (f"\n\nLas tareas se gestionan en la web: {WEB_URL}" if WEB_URL else ""),
    )


async def al_arrancar(app: Application) -> None:
    conectar().close()
    await app.bot.send_message(ADMIN_CHAT_ID, "✅ Mein Planning: bot arrancado")


def main() -> None:
    app = Application.builder().token(BOT_TOKEN).post_init(al_arrancar).build()
    app.add_handler(CommandHandler("start", cmd_start, filters=solo_admin))
    app.add_handler(CommandHandler("hoy", cmd_hoy, filters=solo_admin))
    app.add_handler(CommandHandler("semana", cmd_semana, filters=solo_admin))
    app.add_handler(CommandHandler("copia", cmd_copia, filters=solo_admin))
    app.job_queue.run_repeating(cada_minuto, interval=60, first=5)
    log.info("Bot en marcha")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()

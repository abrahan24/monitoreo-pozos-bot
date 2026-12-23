# ==========================
# COMANDOS TELEGRAM
# ==========================

from telegram import Update
from telegram.ext import ContextTypes

from config import ADMIN_ID
from core.monitor import Monitor
from core.telemetria365 import Telemetria365Monitor
from core.utils import ahora, ahora_dt, estado_caudal


async def cmd_caudales(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message:
        return

    monitor: Monitor = context.application.bot_data["monitor"]

    if not monitor.ultimos:
        await update.message.reply_text("Aún no hay datos cargados.")
        return

    lineas = ["<b>📊 Estado actual</b>", ""]

    for nombre, valor in sorted(monitor.ultimos.items()):
        info = monitor.detalles.get(nombre, {})
        if info:
            lineas.append(monitor._formatear_resumen_pozo(info, valor))
        else:
            estado, emoji = estado_caudal(valor)
            lineas.extend([
                f"{emoji} <b>{nombre}</b>",
                f"Caudal: <b>{valor} L/s</b>",
                f"Estado: <b>{estado}</b>",
            ])

        lineas.append("")

    lineas.extend([f"🕐 {ahora()}"])
    await update.message.reply_text("\n".join(lineas), parse_mode="HTML")


async def cmd_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message:
        return

    monitor: Monitor = context.application.bot_data["monitor"]

    uptime = "N/A"
    if monitor.inicio_browser:
        segundos = int((ahora_dt() - monitor.inicio_browser).total_seconds())
        uptime = f"{segundos // 60} min"

    mensaje = (
        "<b>🤖 Estado del bot</b>\n\n"
        "<b>Navegador</b>\n"
        f"Activo: {'Sí' if monitor.browser else 'No'}\n"
        f"Uptime: {uptime}\n\n"
        "<b>Monitoreo</b>\n"
        f"Pozos cargados: {len(monitor.ultimos)}\n"
        f"Fallos consecutivos: {monitor.fallos_consecutivos}\n\n"
        f"🕐 {ahora()}"
    )

    await update.message.reply_text(mensaje, parse_mode="HTML")


async def cmd_restart(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message:
        return

    if str(update.effective_chat.id) != str(ADMIN_ID):
        await update.message.reply_text("No autorizado. Este comando es solo para el administrador.")
        return

    monitor: Monitor = context.application.bot_data["monitor"]
    usuario = update.effective_user.full_name if update.effective_user else "Desconocido"
    ahora_txt = ahora()

    await update.message.reply_text("Reiniciando navegador...")

    try:
        await monitor.iniciar()
        monitor.fallos_consecutivos = 0

        mensaje_ok = (
            f"✅ <b>Navegador reiniciado correctamente</b>\n\n"
            f"Solicitado por: {usuario}\n"
            f"Fecha: {ahora_txt}\n\n"
            "El monitoreo continuará automáticamente."
        )

        await context.application.bot.send_message(
            chat_id=ADMIN_ID,
            text=mensaje_ok,
            parse_mode="HTML",
        )

    except Exception as e:
        mensaje_error = (
            f"❌ <b>Error al reiniciar</b>\n\n"
            f"{str(e)}\n"
            f"🕐 {ahora_txt}"
        )

        await context.application.bot.send_message(
            chat_id=ADMIN_ID,
            text=mensaje_error,
            parse_mode="HTML",
        )


async def cmd_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message:
        return
    await update.message.reply_text(f"Tu chat ID es: {update.effective_chat.id}")


async def cmd_bomba(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message:
        return

    monitor: Telemetria365Monitor | None = context.application.bot_data.get("monitor_t365")
    if not monitor:
        await update.message.reply_text("Telemetria365 aún no está configurado en este bot.")
        return

    await update.message.reply_text(monitor.resumen_actual(), parse_mode="HTML")


async def cmd_comandos(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message:
        return

    mensaje = (
        "<b>📚 Comandos disponibles</b>\n\n"
        "<b>/caudales</b>\n"
        "Muestra el estado actual de los pozos y sus caudales.\n\n"
        "<b>/status</b>\n"
        "Entrega el estado general del bot y del navegador de monitoreo.\n\n"
        "<b>/riego</b>\n"
        "Calcula el riego semanal para un sector específico.\n\n"
        "<b>/riego_general</b>\n"
        "Calcula el riego semanal para todos los sectores.\n\n"
        "<b>/cancelar</b>\n"
        "Cancela una conversación activa de cálculo de riego.\n\n"
        "<b>/id</b>\n"
        "Muestra tu chat ID.\n\n"
        "<b>/bomba</b>\n"
        "Muestra el estado actual de la bomba configurada en Telemetria365.\n\n"
        "<b>/restart</b>\n"
        "Reinicia el navegador de monitoreo. Solo administrador.\n"
    )

    await update.message.reply_text(mensaje, parse_mode="HTML")


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    print("Error global de Telegram:", context.error)

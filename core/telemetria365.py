import asyncio
import logging
import re
from html import escape

from bs4 import BeautifulSoup
from playwright.async_api import async_playwright
from telegram.error import Forbidden
from telegram.ext import Application

from config import (
    CHATS,
    T365_ALERTA_INTERVALO,
    T365_CAUDAL_BAJA_DELTA,
    T365_CAUDAL_MINIMO,
    T365_CHECK_INTERVAL,
    T365_DATA_URL,
    T365_LOGIN_URL,
    T365_PASSWORD,
    T365_PROXY_PASSWORD,
    T365_PROXY_SERVER,
    T365_PROXY_USERNAME,
    T365_REPORTE_INTERVAL,
    T365_RESTART_BROWSER_INTERVAL,
    T365_TITLE,
    T365_USERNAME,
)
from core.utils import ahora, ahora_dt

logger = logging.getLogger(__name__)


class Telemetria365Monitor:
    def __init__(self):
        self.playwright = None
        self.browser = None
        self.context = None
        self.page = None

        self.titulo = T365_TITLE
        self.caudal_minimo = T365_CAUDAL_MINIMO
        self.delta_descenso = T365_CAUDAL_BAJA_DELTA
        self.intervalo_alerta = T365_ALERTA_INTERVALO
        self.check_interval = T365_CHECK_INTERVAL
        self.reporte_interval = T365_REPORTE_INTERVAL
        self.restart_interval = T365_RESTART_BROWSER_INTERVAL

        self.ultimos = {}
        self.detalles = {}
        self.alertas_bajo = {}
        self.alertas_descenso = {}
        self.estado_bajo = {}
        self.ultimo_reporte = None
        self.inicio_browser = None

        self.fallos_consecutivos = 0
        self.max_fallos = 3
        self.lock_reinicio = asyncio.Lock()

    async def cerrar_recursos(self):
        if self.context:
            try:
                await self.context.close()
            except Exception:
                pass
            self.context = None

        if self.browser:
            try:
                await self.browser.close()
            except Exception:
                pass
            self.browser = None

        if self.playwright:
            try:
                await self.playwright.stop()
            except Exception:
                pass
            self.playwright = None

        self.page = None

    async def iniciar(self):
        async with self.lock_reinicio:
            await self.cerrar_recursos()

            if not T365_USERNAME or not T365_PASSWORD:
                raise ValueError("Faltan variables de entorno T365_USERNAME o T365_PASSWORD.")

            self.playwright = await async_playwright().start()

            launch_kwargs = {
                "headless": True,
                "args": [
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                    "--disable-gpu",
                ],
            }

            if T365_PROXY_SERVER:
                proxy = {"server": T365_PROXY_SERVER}
                if T365_PROXY_USERNAME:
                    proxy["username"] = T365_PROXY_USERNAME
                if T365_PROXY_PASSWORD:
                    proxy["password"] = T365_PROXY_PASSWORD
                launch_kwargs["proxy"] = proxy
                logger.info("Telemetria365 usando proxy configurado en T365_PROXY_SERVER.")

            self.browser = await self.playwright.chromium.launch(**launch_kwargs)
            self.context = await self.browser.new_context()
            self.page = await self.context.new_page()

            await self.login()
            self.inicio_browser = ahora_dt()

    async def _fill_first(self, selectors: list[str], value: str):
        last_error = None
        for selector in selectors:
            try:
                await self.page.fill(selector, value, timeout=8000)
                return
            except Exception as exc:
                last_error = exc
        raise last_error or ValueError("No se encontró un selector de formulario válido.")

    async def _click_first(self, selectors: list[str]):
        last_error = None
        for selector in selectors:
            try:
                await self.page.click(selector, timeout=8000)
                return
            except Exception as exc:
                last_error = exc
        raise last_error or ValueError("No se encontró un selector de botón válido.")

    async def login(self):
        await self.page.goto(T365_LOGIN_URL, timeout=60000, wait_until="domcontentloaded")

        await self._fill_first(
            [
                "input[name='usuario']",
                "input[name='username']",
                "input[placeholder*='Usuario']",
                "input[type='text']",
            ],
            T365_USERNAME,
        )

        await self._fill_first(
            [
                "input[name='password']",
                "input[name='clave']",
                "input[placeholder*='Contraseña']",
                "input[type='password']",
            ],
            T365_PASSWORD,
        )

        await self._click_first(
            [
                "button[type='submit']",
                "input[type='submit']",
                "#loading",
            ]
        )
        await self.page.wait_for_timeout(4000)

    async def _verificar_sesion(self) -> bool:
        url = (self.page.url or "").lower()
        if "login" in url:
            await self.login()
            return True

        try:
            if await self.page.locator("input[type='password']").count() > 0:
                await self.login()
                return True
        except Exception:
            pass

        return False

    @staticmethod
    def _to_float(valor: str | None) -> float | None:
        if valor is None:
            return None
        try:
            return float(valor.replace(",", "."))
        except ValueError:
            return None

    def _parsear_tabla_html(self, html: str) -> dict:
        soup = BeautifulSoup(html, "html.parser")
        tablas = soup.find_all("table")

        for tabla in tablas:
            headers = [
                th.get_text(" ", strip=True).lower()
                for th in tabla.select("thead th")
            ]
            if "caudal" not in headers or ("rtu" not in headers and "id" not in headers):
                continue

            idx_rtu = headers.index("rtu") if "rtu" in headers else None
            idx_id = headers.index("id") if "id" in headers else None
            idx_fecha = headers.index("fecha_hora") if "fecha_hora" in headers else None
            idx_caudal = headers.index("caudal")
            idx_nivel = headers.index("nivel") if "nivel" in headers else None
            idx_estado = headers.index("estado") if "estado" in headers else None
            idx_fallas = headers.index("fallas") if "fallas" in headers else None

            datos = {}
            for tr in tabla.select("tbody tr"):
                celdas = [td.get_text(" ", strip=True) for td in tr.find_all("td")]
                if len(celdas) < len(headers):
                    continue

                nombre = celdas[idx_rtu] if idx_rtu is not None else celdas[0]
                rtu_id = celdas[idx_id] if idx_id is not None else None
                fecha_hora = celdas[idx_fecha] if idx_fecha is not None else None
                caudal = self._to_float(celdas[idx_caudal])
                nivel = self._to_float(celdas[idx_nivel]) if idx_nivel is not None else None
                fallas = celdas[idx_fallas] if idx_fallas is not None else None
                estado = fallas or (celdas[idx_estado] if idx_estado is not None else None)

                if not nombre:
                    nombre = self.titulo

                datos[nombre] = {
                    "nombre": nombre,
                    "id": rtu_id,
                    "fecha_hora": fecha_hora,
                    "caudal": caudal if caudal is not None else 0.0,
                    "nivel": nivel,
                    "estado": estado,
                    "fallas": fallas,
                    "texto_crudo": " | ".join(celdas),
                }

            if datos:
                return datos

        return {}

    def _parsear_bloques_genericos(self, html: str) -> dict:
        soup = BeautifulSoup(html, "html.parser")
        body = soup.get_text(" ", strip=True)
        if not body:
            return {}

        texto = re.sub(r"\s+", " ", body).strip()
        caudal_match = re.search(
            r"(?:Caudal|Flujo)\s*[: ]\s*([-0-9.,]+)\s*(?:L/s|l/s)?",
            texto,
            re.IGNORECASE,
        )

        if not caudal_match:
            return {}

        nombre = self.titulo
        ult_dato_match = re.search(r"Ult\.\s*dato\s*hace:\s*(\d+)\s*min", texto, re.IGNORECASE)

        return {
            nombre: {
                "nombre": nombre,
                "id": None,
                "fecha_hora": None,
                "caudal": self._to_float(caudal_match.group(1)) or 0.0,
                "nivel": None,
                "estado": None,
                "fallas": None,
                "ult_dato_min": int(ult_dato_match.group(1)) if ult_dato_match else None,
                "texto_crudo": texto,
            }
        }

    async def obtener_datos(self) -> dict:
        await self.page.goto(T365_DATA_URL, timeout=60000, wait_until="domcontentloaded")
        await self.page.wait_for_timeout(4000)

        if await self._verificar_sesion():
            await self.page.goto(T365_DATA_URL, timeout=60000, wait_until="domcontentloaded")
            await self.page.wait_for_timeout(4000)

        html = await self.page.content()
        datos = self._parsear_tabla_html(html)
        if not datos:
            datos = self._parsear_bloques_genericos(html)

        if not datos:
            raise ValueError("No se pudieron extraer datos desde Telemetria365.")

        return datos

    async def enviar(self, app: Application, mensaje: str):
        for chat in CHATS:
            try:
                await app.bot.send_message(
                    chat_id=chat,
                    text=mensaje,
                    parse_mode="HTML",
                )
            except Forbidden as e:
                logger.warning("Telemetria365: no se pudo enviar a chat_id=%s (bot bloqueado o sin permisos): %s", chat, e)
            except Exception as e:
                logger.error("Telemetria365: error Telegram enviando a chat_id=%s: %s", chat, e)

    def _estado_caudal(self, caudal: float) -> tuple[str, str]:
        if caudal <= 0:
            return "SIN FLUJO", "🔴"
        if caudal < self.caudal_minimo:
            return "BAJO", "🟠"
        return "NORMAL", "🟢"

    def _formatear_resumen(self, info: dict, caudal: float, anterior: float | None = None) -> str:
        nombre = escape(str(info.get("nombre") or self.titulo), quote=False)
        estado, emoji = self._estado_caudal(caudal)
        rtu_id = escape(str(info.get("id") or "-"), quote=False)
        fecha_hora = escape(str(info.get("fecha_hora") or "-"), quote=False)
        nivel = info.get("nivel")
        nivel_txt = f"{nivel:.1f}" if isinstance(nivel, (int, float)) else "-"
        ult_dato_min = info.get("ult_dato_min")
        ult_dato_txt = f"{ult_dato_min} min" if ult_dato_min is not None else "-"
        fallas = escape(str(info.get("fallas") or "-"), quote=False)

        lineas = [
            f"{emoji} <b>{nombre}</b>",
            f"ID: <b>{rtu_id}</b>",
            f"Fecha/Hora: <b>{fecha_hora}</b>",
            f"Caudal: <b>{caudal:.1f} L/s</b>",
            f"Nivel: <b>{nivel_txt}</b>",
            f"Estado: <b>{escape(estado, quote=False)}</b>",
            f"Fallas: <b>{fallas}</b>",
            f"Último dato hace: <b>{escape(ult_dato_txt, quote=False)}</b>",
        ]

        if anterior is not None:
            delta = caudal - anterior
            lineas.append(f"Cambio: <b>{delta:+.1f} L/s</b>")

        return "\n".join(lineas)

    def _formatear_alerta_base(self, info: dict) -> str:
        nombre = escape(str(info.get("nombre") or self.titulo), quote=False)
        rtu_id = escape(str(info.get("id") or "-"), quote=False)
        fecha_hora = escape(str(info.get("fecha_hora") or "-"), quote=False)
        nivel = info.get("nivel")
        nivel_txt = f"{nivel:.1f}" if isinstance(nivel, (int, float)) else "-"
        fallas = escape(str(info.get("fallas") or "-"), quote=False)

        return (
            f"Bomba: <b>{nombre}</b>\n"
            f"ID: <b>{rtu_id}</b>\n"
            f"Fecha/Hora: <b>{fecha_hora}</b>\n"
            f"Nivel: <b>{nivel_txt}</b>\n"
            f"Fallas: <b>{fallas}</b>"
        )

    async def procesar_alertas(self, app: Application, info: dict, anterior: float | None):
        nombre = info["nombre"]
        caudal = info.get("caudal", 0.0)
        ahora_ts = ahora_dt()
        bajo = caudal < self.caudal_minimo
        estaba_bajo = self.estado_bajo.get(nombre, False)
        ultima_alerta_bajo = self.alertas_bajo.get(nombre)
        ultima_alerta_descenso = self.alertas_descenso.get(nombre)

        if bajo:
            if (not estaba_bajo) or (
                not ultima_alerta_bajo
                or (ahora_ts - ultima_alerta_bajo).total_seconds() >= self.intervalo_alerta
            ):
                mensaje = (
                    f"<b>🟠 Caudal bajo en {escape(self.titulo, quote=False)}</b>\n\n"
                    f"{self._formatear_alerta_base(info)}\n"
                    f"Caudal actual: <b>{caudal:.1f} L/s</b>\n"
                    f"Umbral mínimo: <b>{self.caudal_minimo:.1f} L/s</b>\n"
                    f"Fecha: {ahora()}"
                )
                if anterior is not None:
                    mensaje += f"\nCambio vs lectura anterior: <b>{caudal - anterior:+.1f} L/s</b>"
                await self.enviar(app, mensaje)
                self.alertas_bajo[nombre] = ahora_ts
            self.estado_bajo[nombre] = True
            return

        if estaba_bajo:
            mensaje = (
                f"<b>✅ Caudal recuperado en {escape(self.titulo, quote=False)}</b>\n\n"
                f"{self._formatear_alerta_base(info)}\n"
                f"Caudal actual: <b>{caudal:.1f} L/s</b>\n"
                f"Umbral mínimo: <b>{self.caudal_minimo:.1f} L/s</b>\n"
                f"Fecha: {ahora()}"
            )
            await self.enviar(app, mensaje)

        self.estado_bajo[nombre] = False

        if anterior is not None and caudal < anterior - self.delta_descenso:
            if (
                not ultima_alerta_descenso
                or (ahora_ts - ultima_alerta_descenso).total_seconds() >= self.intervalo_alerta
            ):
                mensaje = (
                    f"<b>📉 Caudal en descenso en {escape(self.titulo, quote=False)}</b>\n\n"
                    f"{self._formatear_alerta_base(info)}\n"
                    f"Caudal anterior: <b>{anterior:.1f} L/s</b>\n"
                    f"Caudal actual: <b>{caudal:.1f} L/s</b>\n"
                    f"Variación: <b>{caudal - anterior:+.1f} L/s</b>\n"
                    f"Fecha: {ahora()}"
                )
                await self.enviar(app, mensaje)
                self.alertas_descenso[nombre] = ahora_ts

    async def reporte_horario(self, app: Application):
        ahora_actual = ahora_dt()

        if self.ultimo_reporte and (ahora_actual - self.ultimo_reporte).total_seconds() < self.reporte_interval:
            return

        if not self.ultimos:
            return

        items_ordenados = sorted(self.ultimos.items(), key=lambda x: x[1])
        detalle = "\n\n".join(
            self._formatear_resumen(self.detalles.get(nombre, {}), caudal)
            for nombre, caudal in items_ordenados
        )

        mensaje = (
            f"<b>📡 Estado operativo {escape(self.titulo, quote=False)}</b>\n"
            f"<i>Resumen automático</i>\n\n"
            f"{detalle}\n\n"
            f"🕒 <b>Hora de monitoreo:</b> {ahora()}"
        )

        await self.enviar(app, mensaje)
        self.ultimo_reporte = ahora_actual

    def resumen_actual(self) -> str:
        if not self.ultimos:
            return f"Aún no hay datos cargados para {self.titulo}."

        items_ordenados = sorted(self.ultimos.items(), key=lambda x: x[1], reverse=True)
        lineas = [f"<b>📡 Estado actual {escape(self.titulo, quote=False)}</b>", ""]

        for nombre, caudal in items_ordenados:
            info = self.detalles.get(nombre, {})
            lineas.append(self._formatear_resumen(info, caudal))
            lineas.append("")

        lineas.append(f"🕒 {ahora()}")
        return "\n".join(lineas)

    async def loop(self, app: Application):
        while True:
            try:
                if self.inicio_browser and (ahora_dt() - self.inicio_browser).total_seconds() > self.restart_interval:
                    await asyncio.sleep(2)
                    await self.iniciar()
                    await asyncio.sleep(self.check_interval)
                    continue

                datos = await self.obtener_datos()
                self.fallos_consecutivos = 0

                for nombre, info in datos.items():
                    caudal = info.get("caudal", 0.0)
                    anterior = self.ultimos.get(nombre)

                    self.ultimos[nombre] = caudal
                    self.detalles[nombre] = info

                    await self.procesar_alertas(app, info, anterior)

                await self.reporte_horario(app)

            except Exception:
                self.fallos_consecutivos += 1

                if self.fallos_consecutivos >= self.max_fallos:
                    await asyncio.sleep(10)
                    try:
                        await self.iniciar()
                    except Exception:
                        pass
                    self.fallos_consecutivos = 0
                else:
                    await asyncio.sleep(30)

            await asyncio.sleep(self.check_interval)

# Continuacion del proyecto

Fecha de corte: 2026-07-01

## Estado actual

El proyecto ya tiene incorporado lo siguiente:

- Comando `/comandos` para listar comandos disponibles y su utilidad.
- Segundo monitor para Telemetria365 en `core/telemetria365.py`.
- Comando `/bomba` para ver el estado actual de la bomba de Telemetria365.
- Alertas de Telemetria365 por:
  - caudal bajo bajo el umbral configurado
  - descenso de caudal respecto a la lectura anterior
  - recuperacion de caudal
- Mensajes de alerta enriquecidos con:
  - `RTU`
  - `ID`
  - `Fecha/Hora`
  - `Caudal`
  - `Nivel`
  - `Fallas`
- Soporte de proxy por entorno para Telemetria365.
- Script `scripts/check_ip.py` para verificar IP publica y geolocalizacion.
- Documentacion basica de variables de entorno en `README.md`.

## Archivos modificados

- `app.py`
- `config.py`
- `README.md`
- `requirements.txt`
- `bot/commands.py`
- `bot/handlers.py`
- `core/telemetria365.py`
- `scripts/check_ip.py`

## Variables de entorno relevantes

### Bot principal

- `TELEGRAM_TOKEN`
- `LEM_USERNAME`
- `LEM_PASSWORD`
- `CHAT_IDS`
- `ADMIN_ID`
- `TELEGRAM_ALERT_CHAT_ID`

### Telemetria365

- `T365_USERNAME`
- `T365_PASSWORD`
- `T365_LOGIN_URL`
- `T365_DATA_URL`
- `T365_TITLE`
- `T365_CAUDAL_MINIMO`
- `T365_CAUDAL_BAJA_DELTA`
- `T365_CHECK_INTERVAL`
- `T365_REPORTE_INTERVAL`
- `T365_RESTART_BROWSER_INTERVAL`
- `T365_ALERTA_INTERVALO`

### Proxy para Telemetria365

- `T365_PROXY_SERVER`
- `T365_PROXY_USERNAME`
- `T365_PROXY_PASSWORD`

## Uso del proxy

El proxy se aplica solo al monitor de Telemetria365.

Formatos posibles:

```env
T365_PROXY_SERVER=http://host:puerto
```

```env
T365_PROXY_SERVER=socks5://host:puerto
```

Si el proxy requiere autenticacion:

```env
T365_PROXY_USERNAME=usuario
T365_PROXY_PASSWORD=clave
```

## Script de IP

El script `scripts/check_ip.py` sirve para validar:

- IP publica
- pais
- ciudad
- ASN / proveedor

Uso:

```bash
python scripts/check_ip.py
```

Con proxy:

```bash
python scripts/check_ip.py --proxy socks5://127.0.0.1:1080
```

## Telemetria365

La pagina ya confirmada muestra una tabla con estas columnas:

- `RTU`
- `ID`
- `Fecha_Hora`
- `Caudal`
- `Nivel`
- `Estado`
- `Fallas`

El monitor actual parsea esa tabla directamente.

## Pendiente

### Pendiente tecnico

- Confirmar que el login de Telemetria365 funciona en produccion con las credenciales reales.
- Confirmar que la salida de red usada por el bot es aceptada por Telemetria365.
- Configurar un proxy o salida de red valida si el acceso sigue bloqueado desde el VPS actual.
- Probar el comando `/bomba` con datos reales.
- Verificar que las alertas se envian correctamente a los chats configurados.

### Pendiente de infraestructura

- Definir si el proxy sera:
  - un VPS propio en un pais permitido
  - un proxy comercial
  - una VPN a nivel de sistema
- Si se usa SOCKS5 local, instalar y configurar el servicio en el VPS.

### Pendiente de mantenimiento

- Agregar pruebas automatizadas.
- Mejorar la documentacion de despliegue.
- Revisar logs y manejo de errores del monitor de Telemetria365 con datos reales.

## Estado de ejecucion

Validado hasta ahora:

- Sintaxis Python de los archivos tocados.
- Estructura del parser de Telemetria365 segun el HTML compartido.
- Registro de comando `/comandos`.

No validado aun en ambiente real:

- Login real contra Telemetria365 desde el VPS.
- Funcionamiento del proxy con Telemetria365.
- Recepcion de mensajes en Telegram con el nuevo monitor.

## Proximo paso recomendado

1. Definir y probar la salida de red para Telemetria365.
2. Ejecutar el bot en un entorno real.
3. Ajustar el parser solo si cambia el HTML.


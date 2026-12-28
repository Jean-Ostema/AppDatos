"""Envío automático del informe por correo (cada día, semana o mes).

Se configura una vez el correo que envía (Gmail, Outlook, Office 365 o cualquier servidor SMTP) y luego cada envío:
qué tabla, a quién, cada cuánto, a qué hora y en qué formato (PDF, Word, PowerPoint o Excel con los datos limpios).

Mientras DataCleanboard esté abierto, la app revisa cada medio minuto si toca enviar. Si el computador estuvo apagado a la hora
del envío, se manda apenas se vuelva a abrir DataCleanboard (con los datos actualizados desde la nube o la base conectada).

Cada cuenta de usuario tiene su propia configuración (archivo envios_<cuenta>.json en la carpeta de DataCleanboard).
"""
from __future__ import annotations

import calendar
import datetime as dt
import json
import os
import re
import secrets
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr, make_msgid

from .cuentas import carpeta_datos

PROVEEDORES = {
    "Gmail": ("smtp.gmail.com", 587),
    "Outlook / Hotmail": ("smtp-mail.outlook.com", 587),
    "Office 365 (correo de empresa)": ("smtp.office365.com", 587),
    "Yahoo": ("smtp.mail.yahoo.com", 587),
    "Otro servidor": ("", 587),
}
FRECUENCIAS = ("Cada día", "Cada semana", "Cada mes")
DIAS_SEMANA = ("Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo")
FORMATOS = ("PDF", "Word", "PowerPoint", "Excel (datos limpios)")
_CORREO = re.compile(r"^[^@\s,;]+@[^@\s,;]+\.[^@\s,;]+$")


# ─────────────────────────── guardar y leer ───────────────────────────
def _archivo(cuenta: str | None):
    nombre = re.sub(r"[^a-z0-9._-]", "_", (cuenta or "local").lower())
    return carpeta_datos() / f"envios_{nombre}.json"


def cargar(cuenta: str | None) -> dict:
    try:
        d = json.loads(_archivo(cuenta).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    d.setdefault("smtp", {})
    d.setdefault("envios", [])
    return d


def guardar(cuenta: str | None, datos: dict) -> None:
    ruta = _archivo(cuenta)
    tmp = ruta.with_suffix(".tmp")
    tmp.write_text(json.dumps(datos, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    os.replace(tmp, ruta)
    try:
        os.chmod(ruta, 0o600)          # lleva la clave de aplicación del correo: solo la lee esta cuenta del computador
    except OSError:
        pass


def destinatarios(texto: str) -> list[str]:
    """«a@x.cl; b@y.com, c@z.cl» -> lista. Lanza ValueError si alguno no parece un correo."""
    lista = [x.strip() for x in re.split(r"[,;\s]+", texto or "") if x.strip()]
    malos = [x for x in lista if not _CORREO.match(x)]
    if malos:
        raise ValueError("Estos no parecen correos: " + ", ".join(malos))
    if not lista:
        raise ValueError("Escribe al menos un destinatario.")
    return lista


def nuevo_envio(tabla: str, para: list[str], frecuencia: str, hora: str = "08:00", dia_semana: int = 0, dia_mes: int = 1,
                formatos: list[str] | None = None, asunto: str = "", mensaje: str = "") -> dict:
    if frecuencia not in FRECUENCIAS:
        raise ValueError("Frecuencia desconocida.")
    _hora(hora)
    return dict(id=secrets.token_hex(4), tabla=tabla, para=para, frecuencia=frecuencia, hora=hora, dia_semana=int(dia_semana),
                dia_mes=int(dia_mes), formatos=list(formatos or ["PDF"]), asunto=asunto.strip(), mensaje=mensaje.strip(),
                activo=True, creado=dt.datetime.now().isoformat(timespec="seconds"), ultimo_envio=None, ultimo_error=None,
                historial=[])


# ─────────────────────────── calendario ───────────────────────────
def _hora(h: str) -> tuple[int, int]:
    m = re.match(r"^(\d{1,2}):(\d{2})$", (h or "").strip())
    if not m or int(m.group(1)) > 23 or int(m.group(2)) > 59:
        raise ValueError("La hora debe ser HH:MM, por ejemplo 08:30.")
    return int(m.group(1)), int(m.group(2))


def _fecha_mes(anio: int, mes: int, dia: int, hh: int, mm: int) -> dt.datetime:
    """Día del mes; si el mes es más corto (31 en febrero) se usa el último día. dia=0 significa «último día»."""
    ultimo = calendar.monthrange(anio, mes)[1]
    return dt.datetime(anio, mes, ultimo if dia <= 0 else min(dia, ultimo), hh, mm)


def proximo(envio: dict, desde: dt.datetime) -> dt.datetime:
    """Próxima fecha de envío estrictamente después de `desde`."""
    hh, mm = _hora(envio["hora"])
    f = envio["frecuencia"]
    if f == "Cada día":
        c = desde.replace(hour=hh, minute=mm, second=0, microsecond=0)
        return c if c > desde else c + dt.timedelta(days=1)
    if f == "Cada semana":
        c = desde.replace(hour=hh, minute=mm, second=0, microsecond=0) + dt.timedelta(days=(envio["dia_semana"] - desde.weekday()) % 7)
        return c if c > desde else c + dt.timedelta(days=7)
    anio, mes = desde.year, desde.month
    for _ in range(3):
        c = _fecha_mes(anio, mes, envio["dia_mes"], hh, mm)
        if c > desde:
            return c
        anio, mes = (anio + 1, 1) if mes == 12 else (anio, mes + 1)
    raise ValueError("No se pudo calcular la fecha")      # no ocurre


def toca(envio: dict, ahora: dt.datetime | None = None) -> bool:
    """¿Hay que enviarlo ahora? Si nunca se envió, cuenta desde que se creó (no se manda apenas se crea)."""
    if not envio.get("activo", True):
        return False
    ahora = ahora or dt.datetime.now()
    if envio.get("reintentar") and dt.datetime.fromisoformat(envio["reintentar"]) > ahora:
        return False
    base = dt.datetime.fromisoformat(envio.get("ultimo_envio") or envio["creado"])
    return proximo(envio, base) <= ahora


def describir(envio: dict) -> str:
    f = envio["frecuencia"]
    if f == "Cada día":
        cuando = f"todos los días a las {envio['hora']}"
    elif f == "Cada semana":
        cuando = f"cada {DIAS_SEMANA[envio['dia_semana']].lower()} a las {envio['hora']}"
    else:
        cuando = ("el último día de cada mes" if envio["dia_mes"] <= 0 else f"el día {envio['dia_mes']} de cada mes") + f" a las {envio['hora']}"
    return f"«{envio['tabla']}» {cuando} · {', '.join(envio['formatos'])} → {', '.join(envio['para'])}"


def anotar(envio: dict, ok: bool, detalle: str, cuando: dt.datetime | None = None) -> None:
    cuando = cuando or dt.datetime.now()
    if ok:
        envio.update(ultimo_envio=cuando.isoformat(timespec="seconds"), ultimo_error=None, reintentar=None)
    else:       # no se reintenta en cada revisión: vuelve a probar en una hora
        envio.update(ultimo_error=f"{cuando:%d-%m-%Y %H:%M} · {detalle}",
                     reintentar=(cuando + dt.timedelta(hours=1)).isoformat(timespec="seconds"))
    envio.setdefault("historial", []).append([cuando.isoformat(timespec="seconds"), "Enviado" if ok else "Error", detalle])
    envio["historial"] = envio["historial"][-30:]


# ─────────────────────────── armar y enviar ───────────────────────────
def armar(smtp: dict, envio: dict, adjuntos: list[tuple[str, bytes, str]], fecha: dt.datetime | None = None) -> EmailMessage:
    """adjuntos: [(nombre_archivo, bytes, tipo_mime)]."""
    from .idioma import t
    fecha = fecha or dt.datetime.now()
    msg = EmailMessage()
    msg["Subject"] = envio.get("asunto") or f"{t('Informe')} {envio['tabla']} · {fecha:%d-%m-%Y}"
    msg["From"] = formataddr((smtp.get("nombre") or "DataCleanboard", smtp.get("remitente") or smtp["usuario"]))
    msg["To"] = ", ".join(envio["para"])
    msg["Message-ID"] = make_msgid(domain="datalab.local")
    cuerpo = envio.get("mensaje") or t("Hola:\n\nTe enviamos el informe actualizado de «{tabla}» al {fecha}.\n\n"
                                      "Este correo se envió automáticamente desde DataCleanboard.")
    msg.set_content(cuerpo.replace("{tabla}", envio["tabla"]).replace("{fecha}", f"{fecha:%d-%m-%Y %H:%M}"))
    for nombre, datos, mime in adjuntos:
        principal, sub = mime.split("/", 1)
        msg.add_attachment(datos, maintype=principal, subtype=sub, filename=nombre)
    return msg


def enviar(smtp: dict, msg: EmailMessage, timeout: int = 60) -> None:
    """Envía por SMTP con TLS (puerto 587, STARTTLS) o SSL (puerto 465)."""
    servidor, puerto = (smtp.get("servidor") or "").strip(), int(smtp.get("puerto") or 587)
    if not servidor or not smtp.get("usuario") or not smtp.get("clave"):
        raise ValueError("Falta configurar el correo que envía (servidor, usuario y clave).")
    ctx = ssl.create_default_context()
    if puerto == 465:
        with smtplib.SMTP_SSL(servidor, puerto, timeout=timeout, context=ctx) as s:
            s.login(smtp["usuario"], smtp["clave"])
            s.send_message(msg)
    else:
        with smtplib.SMTP(servidor, puerto, timeout=timeout) as s:
            s.starttls(context=ctx)
            s.login(smtp["usuario"], smtp["clave"])
            s.send_message(msg)


def error_legible(e: Exception) -> str:
    t = str(e)
    if isinstance(e, smtplib.SMTPAuthenticationError) or "535" in t or "Username and Password not accepted" in t:
        return ("El servidor rechazó el usuario o la clave. En Gmail y Outlook usa una «contraseña de aplicación», "
                "no tu contraseña normal.")
    if isinstance(e, (TimeoutError, OSError)) and not isinstance(e, smtplib.SMTPException):
        return f"No se pudo conectar con el servidor de correo ({t}). Revisa la dirección, el puerto y tu internet."
    return t

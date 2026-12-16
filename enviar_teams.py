"""
Envia mensajes por Microsoft Teams a traves de un flujo de Power Automate.
No requiere iniciar sesion: el script llama a la URL del flujo, leida de la variable de entorno
TEAMS_WEBHOOK_URL o del archivo "webhook_url.txt".

FORMA MAS FACIL: edita la seccion CONFIGURACION de abajo y ejecuta
    python enviar_teams.py

Desde otro script de Python (con este archivo y webhook_url.txt en la misma carpeta):
    from enviar_teams import enviar_mensaje
    enviar_mensaje(["user1@example.com", "user2@example.com"], "Termino el bot")
    enviar_mensaje("user1@example.com", "Adjunto el reporte", archivos=[r"C:\ruta\reporte.xlsx"])
"""

# =============================== CONFIGURACION ===============================

# A quien(es) enviar. Agrega o quita correos de la lista.
DESTINATARIOS = [
    "user@example.com"
]

# Mensaje a enviar. Acepta formato tipo Markdown:
#   **negrita**, *cursiva*, `codigo`, [texto](https://link), listas con "- ",
#   titulos con "# " y tablas con | columna | columna |

MENSAJE = f"""# Reporte de prueba
Hola! Este mensaje lo envió **Python** automáticamente.
"""

# Archivos a adjuntar (rutas completas). Se suben a tu OneDrive, carpeta
# "Adjuntos Teams", y en el mensaje llega el enlace. Deja [] para no adjuntar.
ARCHIVOS = [
    # r"C:\path\to\report.xlsx"
]

REPETICIONES = 1      # Cuantas veces enviar el mensaje a cada persona
PAUSA_SEGUNDOS = 1    # Espera entre un envio y el siguiente

# =============================================================================

import base64
import html
import os
from datetime import datetime
import re
import time

import requests

CARPETA = os.path.dirname(os.path.abspath(__file__))
ARCHIVO_URL = os.path.join(CARPETA, "webhook_url.txt")                      # flujo de mensajes
ARCHIVO_URL_ADJUNTOS = os.path.join(CARPETA, "webhook_archivos_url.txt")  # flujo de archivos


def _leer_url(ruta=ARCHIVO_URL, variable="TEAMS_WEBHOOK_URL"):
    url = os.getenv(variable, "").strip()
    if url:
        return url
    if not os.path.exists(ruta):
        raise RuntimeError(f"No existe {ruta}. Crea ese archivo y pega dentro la URL del flujo.")
    with open(ruta, encoding="utf-8-sig") as f:
        url = f.read().strip()
    if not url.startswith("https://"):
        raise RuntimeError(f"La URL en {ruta} no es valida. Debe empezar por https://")
    return url


def _formato_linea(texto):
    t = html.escape(texto, quote=False)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"\*(.+?)\*", r"<i>\1</i>", t)
    t = re.sub(r"`(.+?)`", r"<code>\1</code>", t)
    t = re.sub(r"\[(.+?)\]\((https?://[^\s)]+)\)", r'<a href="\2">\1</a>', t)
    return t


def _celdas(linea):
    return [c.strip() for c in linea.strip().strip("|").split("|")]


def markdown_a_html(texto):
    """Convierte Markdown sencillo (incluidas tablas) al HTML que muestra Teams."""
    lineas = texto.strip().splitlines()
    partes, i = [], 0
    while i < len(lineas):
        linea = lineas[i].strip()
        siguiente = lineas[i + 1].strip() if i + 1 < len(lineas) else ""

        # Tabla: fila de encabezados seguida de |---|---|
        if linea.startswith("|") and re.fullmatch(r"\|?[\s:\-|]+\|?", siguiente or "x"):
            estilo = 'style="border:1px solid #999;padding:4px 8px"'
            filas = [f"<tr>{''.join(f'<th {estilo}>{_formato_linea(c)}</th>' for c in _celdas(linea))}</tr>"]
            i += 2
            while i < len(lineas) and lineas[i].strip().startswith("|"):
                celdas = "".join(f"<td {estilo}>{_formato_linea(c)}</td>" for c in _celdas(lineas[i]))
                filas.append(f"<tr>{celdas}</tr>")
                i += 1
            partes.append(f'<table style="border-collapse:collapse">{"".join(filas)}</table>')
            continue

        # Lista con "- " o "* "
        if re.match(r"[-*] ", linea):
            items = []
            while i < len(lineas) and re.match(r"[-*] ", lineas[i].strip()):
                items.append(f"<li>{_formato_linea(lineas[i].strip()[2:])}</li>")
                i += 1
            partes.append(f"<ul>{''.join(items)}</ul>")
            continue

        if linea.startswith("#"):
            partes.append(f"<p><b>{_formato_linea(linea.lstrip('#').strip())}</b></p>")
        elif linea:
            partes.append(f"<p>{_formato_linea(linea)}</p>")
        i += 1
    return "".join(partes)


def _leer_archivos(rutas):
    """Lee los archivos y los deja en base64, que es como los recibe el flujo."""
    archivos = []
    for ruta in rutas:
        with open(ruta, "rb") as f:
            archivos.append((os.path.basename(ruta), base64.b64encode(f.read()).decode("ascii")))
    return archivos


def _publicar(url, datos, destinatario):
    r = requests.post(url, json=datos, timeout=300)
    if not r.ok:
        raise RuntimeError(f"Error enviando a {destinatario} ({r.status_code}): {r.text}")


def enviar_mensaje(destinatarios, texto, veces=1, pausa_segundos=1, archivos=None):
    """Envia `texto` (Markdown) por Teams a uno o varios correos, con archivos opcionales.

    Sin archivos usa el flujo de mensajes. Con archivos usa el flujo de adjuntos:
    cada archivo se sube a OneDrive ("Adjuntos Teams") y llega como enlace; el
    texto va junto con el primer archivo.
    """
    if isinstance(destinatarios, str):
        destinatarios = [destinatarios]
    contenido = markdown_a_html(texto)
    adjuntos = _leer_archivos(archivos or [])
    url = _leer_url(ARCHIVO_URL_ADJUNTOS, "TEAMS_WEBHOOK_FILES_URL") if adjuntos else _leer_url()

    for destinatario in destinatarios:
        for i in range(1, veces + 1):
            cuerpo = contenido + (f"<p>({i}/{veces})</p>" if veces > 1 else "")
            if not adjuntos:
                _publicar(url, {"para": destinatario, "mensaje": cuerpo}, destinatario)
            for n, (nombre, base64_archivo) in enumerate(adjuntos):
                # Nombre unico para no pisar archivos anteriores en OneDrive
                marca = datetime.now().strftime("%Y%m%d_%H%M%S")
                _publicar(url, {
                    "para": destinatario,
                    "mensaje": cuerpo if n == 0 else "",
                    "nombre": f"{marca}_{nombre}",
                    "contenido": base64_archivo,
                }, destinatario)
                time.sleep(max(pausa_segundos, 1))
            extra = f" con {len(adjuntos)} archivo(s)" if adjuntos else ""
            print(f"[{i}/{veces}] Enviado a {destinatario}{extra}")
            time.sleep(pausa_segundos)


if __name__ == "__main__":
    enviar_mensaje(DESTINATARIOS, MENSAJE, REPETICIONES, PAUSA_SEGUNDOS, ARCHIVOS)

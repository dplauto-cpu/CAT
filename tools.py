"""
tools.py - Herramientas (tools) del agente CAT 2.0.

Cada función puede usarse de forma independiente; además, todas están
registradas en HERRAMIENTAS_CAT para que el bucle del agente (en
main_CAT.py) las invoque por nombre.
"""

import sys
import os
import re
import json
import time

# En Windows, la consola por defecto (cp1252) no sabe imprimir emojis y
# rompe el script con UnicodeEncodeError en el primer print(). Forzamos
# UTF-8 en stdout/stderr para que funcione igual en notebook y en consola.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

import requests
import pandas as pd

import memoria


def limpiar_clave(valor):
    """
    Quita espacios/saltos de línea y comillas sueltas al principio/final
    (habitual al copiar una clave de un .env, JSON o bloque de código).
    """
    if valor is None:
        return None
    return valor.strip().strip('"').strip("'").strip()


# =====================================================
# CONFIGURACIÓN OPCIONAL (variables de entorno)
# =====================================================
# Ninguna de estas tres es obligatoria: las búsquedas funcionan igual sin
# ellas, solo que con límites de peticiones más bajos. Para configurarlas:
#   - PowerShell (Windows):  $env:OPENALEX_API_KEY = "tu_clave"
#   - bash (Linux/Mac):      export OPENALEX_API_KEY="tu_clave"
#
# Se leen con una función (no como constantes fijadas al importar) a
# propósito: en una app de Streamlit, el usuario las escribe en la barra
# lateral DESPUÉS de que este módulo ya se haya importado, así que si las
# leyéramos solo una vez aquí arriba, ese valor nunca se enteraría del
# cambio. Leerlas en cada llamada las mantiene siempre actualizadas, tanto
# en un script de terminal como en una app que vive todo el rato encendida.
def _config_opcional(nombre_env):
    return limpiar_clave(os.environ.get(nombre_env))


# =====================================================
# FUNCIÓN AUXILIAR: Extraer JSON de respuestas del modelo
# =====================================================
def extraer_json(texto):
    """
    Extrae el PRIMER objeto JSON válido de un texto, incluso si viene con
    ruido alrededor o si el modelo encadena más de un objeto JSON seguido.
    json.JSONDecoder().raw_decode() para en cuanto el primer objeto está
    completo e ignora lo que venga después.

    Si eso falla, intenta un rescate específico para el caso de
    "accion": "responder": el modelo a veces cita títulos de artículos que
    ya llevan comillas (p.ej. Proyecto "Arqueometalurgia..."), y al no
    escaparlas dentro de "respuesta" rompe el JSON estricto. En ese caso
    recuperamos el texto igualmente en vez de descartar toda la respuesta.
    """
    if not texto:
        return None

    inicio = texto.find("{")
    if inicio == -1:
        return None

    try:
        objeto, _ = json.JSONDecoder().raw_decode(texto, inicio)
        return objeto
    except json.JSONDecodeError:
        pass

    if re.search(r'"accion"\s*:\s*"responder"', texto):
        rescate = re.search(r'"respuesta"\s*:\s*"(.*)"\s*\}\s*$', texto, re.DOTALL)
        if rescate:
            return {"accion": "responder", "respuesta": rescate.group(1)}

    return None


# =====================================================
# HERRAMIENTA 1: BÚSQUEDA EN SEMANTIC SCHOLAR
# =====================================================
def buscar_semantic_scholar(query, max_results=10, _intentos=3):
    """
    Busca directamente en la API pública de Semantic Scholar
    (api.semanticscholar.org). Usa SEMANTIC_SCHOLAR_API_KEY si está
    configurada (límites más altos); si no, usa el nivel anónimo, que es
    fácil de agotar con pruebas seguidas.

    Si responde 429 (demasiadas peticiones), esperamos el tiempo que indique
    la cabecera 'Retry-After' (Semantic Scholar normalmente no la envía, así
    que usamos un backoff progresivo por defecto) y reintentamos.

    Devuelve una lista de resultados con título, autores, año, DOI,
    enlace a PDF de acceso abierto (si existe) y abstract.
    """
    print(f"🔎 Buscando en Semantic Scholar: '{query}' (máx. {max_results})")

    semantic_scholar_api_key = _config_opcional("SEMANTIC_SCHOLAR_API_KEY")
    headers = {"x-api-key": semantic_scholar_api_key} if semantic_scholar_api_key else {}

    for intento in range(1, _intentos + 1):
        try:
            respuesta = requests.get(
                "https://api.semanticscholar.org/graph/v1/paper/search",
                params={
                    "query": query,
                    "limit": max_results,
                    "fields": "title,authors,year,venue,externalIds,openAccessPdf,url,abstract"
                },
                headers=headers,
                timeout=15
            )

            if respuesta.status_code in (429, 500, 502, 503, 504) and intento < _intentos:
                espera = float(respuesta.headers.get("Retry-After", 5 * intento))
                print(f"   ⏳ HTTP {respuesta.status_code}. Esperando {espera:.0f}s (intento {intento}/{_intentos})...")
                time.sleep(espera)
                continue

            respuesta.raise_for_status()
            datos = respuesta.json()

            resultados = []
            for p in datos.get("data", []):
                acceso_abierto = p.get("openAccessPdf") or {}
                resultados.append({
                    "titulo": p.get("title"),
                    "autores": ", ".join(a.get("name", "") for a in (p.get("authors") or [])),
                    "anio": p.get("year"),
                    "venue": p.get("venue"),
                    "doi": (p.get("externalIds") or {}).get("DOI"),
                    "url": p.get("url"),
                    "acceso_abierto": bool(acceso_abierto.get("url")),
                    "pdf": acceso_abierto.get("url"),
                    "abstract": p.get("abstract")
                })

            print(f"   ✅ {len(resultados)} resultados")
            memoria.guardar_resultados_en_memoria(resultados, fuente="semantic_scholar")
            return json.dumps(resultados, ensure_ascii=False, separators=(",", ":"))

        except requests.exceptions.RequestException as e:
            return json.dumps({"error": f"Error en Semantic Scholar: {e}"}, ensure_ascii=False)

    return json.dumps({"error": "Límite de peticiones de Semantic Scholar agotado tras varios reintentos"}, ensure_ascii=False)


# =====================================================
# HERRAMIENTA 2: BÚSQUEDA EN OPENALEX
# =====================================================
def buscar_openalex(query, max_results=10, _intentos=3):
    """
    Busca directamente en la API pública de OpenAlex (api.openalex.org).
    Usa OPENALEX_API_KEY si está configurada (límites mucho más altos:
    100.000 créditos/día vs. 100 de prueba sin clave). La clave de OpenAlex
    se manda como PARÁMETRO DE QUERY ("api_key=..."), no como cabecera HTTP
    (a diferencia de Semantic Scholar, que sí usa cabecera).

    Si responde 429 (demasiadas peticiones en poco tiempo) reintentamos
    con espera. Si responde 409 (créditos de prueba del día agotados sin
    clave), no reintentamos porque esperar unos segundos no lo arregla:
    avisamos directamente de que hace falta una API key.

    Devuelve una lista de resultados con título, autores, año, DOI,
    acceso abierto y número de citas.
    """
    print(f"🔎 Buscando en OpenAlex: '{query}' (máx. {max_results})")

    openalex_api_key = _config_opcional("OPENALEX_API_KEY")
    email_contacto = _config_opcional("EMAIL_CONTACTO")

    parametros = {
        "search": query,
        "per-page": max_results
    }
    if openalex_api_key:
        parametros["api_key"] = openalex_api_key
    if email_contacto:
        # OpenAlex prioriza ("polite pool") las peticiones que incluyen
        # un email de contacto; es opcional pero recomendado.
        parametros["mailto"] = email_contacto

    for intento in range(1, _intentos + 1):
        try:
            respuesta = requests.get(
                "https://api.openalex.org/works",
                params=parametros,
                timeout=15
            )

            if respuesta.status_code == 409:
                return json.dumps({
                    "error": "OpenAlex: créditos de prueba diarios agotados sin API key. "
                             "Consigue una clave gratuita en openalex.org/settings/api-key."
                }, ensure_ascii=False)

            if respuesta.status_code in (429, 500, 502, 503, 504) and intento < _intentos:
                espera = float(respuesta.headers.get("Retry-After", 3 * intento))
                print(f"   ⏳ HTTP {respuesta.status_code}. Esperando {espera:.0f}s (intento {intento}/{_intentos})...")
                time.sleep(espera)
                continue

            respuesta.raise_for_status()
            datos = respuesta.json()

            resultados = []
            for w in datos.get("results", []):
                autores = ", ".join(
                    (a.get("author") or {}).get("display_name", "")
                    for a in (w.get("authorships") or [])
                )
                acceso_abierto = w.get("open_access") or {}
                resultados.append({
                    "titulo": w.get("title") or w.get("display_name"),
                    "autores": autores,
                    "anio": w.get("publication_year"),
                    "doi": w.get("doi"),
                    "url": w.get("id"),
                    "acceso_abierto": acceso_abierto.get("is_oa", False),
                    "pdf": acceso_abierto.get("oa_url"),
                    "citas": w.get("cited_by_count")
                })

            print(f"   ✅ {len(resultados)} resultados")
            memoria.guardar_resultados_en_memoria(resultados, fuente="openalex")
            return json.dumps(resultados, ensure_ascii=False, separators=(",", ":"))

        except requests.exceptions.RequestException as e:
            return json.dumps({"error": f"Error en OpenAlex: {e}"}, ensure_ascii=False)

    return json.dumps({"error": "Límite de peticiones de OpenAlex agotado tras varios reintentos"}, ensure_ascii=False)


# =====================================================
# HERRAMIENTA 3: MEMORIA A LARGO PLAZO (RAG con ChromaDB)
# =====================================================
def buscar_en_memoria(query, max_results=5):
    """
    Consulta la memoria a largo plazo de CAT: papers ya encontrados en
    búsquedas anteriores (Semantic Scholar/OpenAlex), recuperados por
    similitud semántica sin volver a llamar a ninguna API externa.

    Útil para preguntas sobre búsquedas previas ("de lo que encontraste
    antes, ¿qué hablaba de...") o para evitar repetir una llamada externa
    si ya se buscó algo muy parecido.
    """
    print(f"🧠 Consultando memoria: '{query}' (máx. {max_results})")
    resultados = memoria.buscar_en_memoria(query, max_results=max_results)
    print(f"   ✅ {len(resultados)} resultados en memoria")
    return json.dumps(resultados, ensure_ascii=False, separators=(",", ":"))


# =====================================================
# HERRAMIENTA 4: EXPORTACIÓN LOCAL (PDF/TXT)
# =====================================================
def _carpeta_descargas():
    """
    Devuelve la carpeta de Descargas del usuario (funciona igual en
    Windows, Mac y Linux: ~/Downloads). Se crea si no existe.
    """
    carpeta = os.path.join(os.path.expanduser("~"), "Downloads")
    os.makedirs(carpeta, exist_ok=True)
    return carpeta


def exportar_resultados(formato, data, filename="CAT_Informe"):
    """
    Genera un archivo de texto (.txt) local con los resultados, siempre en
    la carpeta de Descargas del usuario (sin importar desde qué carpeta se
    ejecute el script/notebook).
    ¡Cero tokens!
    """
    ruta_base = os.path.join(_carpeta_descargas(), filename)
    print(f"Generando archivo {formato.upper()}: {ruta_base}")

    try:
        if formato.lower() == "txt":
            with open(f"{ruta_base}.txt", "w", encoding="utf-8") as f:
                if isinstance(data, dict):
                    f.write(json.dumps(data, ensure_ascii=False, indent=2))
                elif isinstance(data, list):
                    for item in data:
                        if isinstance(item, dict):
                            f.write(json.dumps(item, ensure_ascii=False, indent=2))
                            f.write("\n" + "=" * 60 + "\n")
                        else:
                            f.write(str(item) + "\n")
                else:
                    f.write(str(data))

            print(f"   ✅ Archivo TXT generado: {ruta_base}.txt")
            return json.dumps({"mensaje": f"Archivo TXT generado: {ruta_base}.txt", "archivo": f"{ruta_base}.txt"})

        else:
            return json.dumps({"error": f"Formato '{formato}' no soportado (solo 'txt')"}, ensure_ascii=False)

    except Exception as e:
        return json.dumps({"error": f"Error al exportar: {str(e)}"}, ensure_ascii=False)


# =====================================================
# REGISTRO DE HERRAMIENTAS DE CAT
# =====================================================
HERRAMIENTAS_CAT = {
    "buscar_semantic_scholar": buscar_semantic_scholar,
    "buscar_openalex": buscar_openalex,
    "buscar_en_memoria": buscar_en_memoria,
    "exportar_resultados": exportar_resultados,
}

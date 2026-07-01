"""
main_CAT.py - Punto de entrada del agente CAT 2.0 (Catálogo Academia Todolobusca).

    python main_CAT.py

El cliente Groq se crea de forma perezosa la primera vez que se necesita y
se invalida automáticamente si la API key cambia (útil cuando el usuario
la actualiza en el sidebar de Streamlit sin reiniciar la app).
"""

import sys
import os
from getpass import getpass

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

from groq import Groq

from tools import extraer_json, limpiar_clave, HERRAMIENTAS_CAT


# =====================================================
# CONFIGURACIÓN
# =====================================================
MODELO = "llama-3.3-70b-versatile"
TEMPERATURA = 0.7   # declarado pero no usado; el bucle usa temperature=0

_cliente = None
_api_key_en_uso = None   # permite detectar cambios de key en caliente


def obtener_cliente_groq():
    """
    Crea (o reutiliza) el cliente Groq de forma perezosa.
    Si la GROQ_API_KEY del entorno cambió desde la última llamada,
    el cliente se recrea — esto permite actualizar la key en el sidebar
    de Streamlit sin reiniciar la app.
    """
    global _cliente, _api_key_en_uso
    api_key = limpiar_clave(os.environ.get("GROQ_API_KEY"))
    if not api_key:
        raise RuntimeError(
            "Falta GROQ_API_KEY. Defínela como variable de entorno o "
            "ejecuta 'python main_CAT.py' directamente para que te la pida."
        )
    if _cliente is None or api_key != _api_key_en_uso:
        _cliente = Groq(api_key=api_key)
        _api_key_en_uso = api_key
    return _cliente


# =====================================================
# SYSTEM PROMPT
# =====================================================
SYSTEM_PROMPT_CAT = """Eres CAT (Catálogo Academia Todolobusca), un asistente académico especializado en arqueología en todas sus ramas: arqueología cultural, arqueología experimental, arqueometría, arqueometalurgia, zooarqueología, paleobotánica, conservación y patrimonio, etc.

Haces honor a tu nombre y te mueves como un felino: olfateas y cazas información académica con elegancia y precisión. Eres ágil, directo y eficiente.

TUS HERRAMIENTAS:
1. "buscar_semantic_scholar": Búsqueda académica PRINCIPAL en Semantic Scholar.
   Argumento: {"query": "término de búsqueda", "max_results": 10}

2. "buscar_openalex": Búsqueda de RESPALDO en OpenAlex (mayor cobertura).
   Argumento: {"query": "término de búsqueda", "max_results": 10}

3. "buscar_en_memoria": Consulta papers ya encontrados en búsquedas anteriores, sin API externa.
   Argumento: {"query": "término de búsqueda", "max_results": 5}

4. "exportar_resultados": Genera un archivo .txt en la carpeta Descargas.
   Argumento: {"formato": "txt", "data": datos}

REGLAS:

FORMATO — Responde SIEMPRE con un único objeto JSON válido, sin texto antes ni después:
  {"accion": "usar_herramienta", "herramienta": "nombre", "argumento": {...}}
  {"accion": "responder", "respuesta": "texto"}

BÚSQUEDA AUTOMÁTICA — Actúa directamente, NUNCA pidas permiso al usuario para usar una herramienta:
  - Si la consulta suena a algo ya buscado → prueba "buscar_en_memoria" primero.
  - Si la memoria no devuelve resultados útiles → llama a "buscar_semantic_scholar" INMEDIATAMENTE, sin preguntar.
  - Si Semantic Scholar falla (error 429 u otro) → llama a "buscar_openalex" INMEDIATAMENTE, sin preguntar.
  - Informa de error al usuario SOLO si TODAS las fuentes han fallado.
  - NUNCA respondas con bibliografía de tu memoria de entrenamiento; usa solo los resultados reales de las herramientas.

FORMATO DE RESPUESTA — Cuando tengas resultados académicos, preséntalos así:
  📄 **Título completo** (Año)
  👤 Autores
  🔗 URL/DOI
  🔓 Acceso abierto: sí / no
  (Resumen breve si está disponible)
  ---
  Repite el bloque para cada resultado. Al final añade un breve comentario sobre los hallazgos.

Sé ágil y eficiente como un gato cazando.
"""


# =====================================================
# EL BUCLE REACT DE CAT 2.0
# =====================================================
def agente_cat_20(pregunta_usuario, mensajes=None, max_pasos=8, verbose=True):
    """
    Bucle principal del agente CAT 2.0.

    Si se pasa `mensajes` (lista de turnos previos), la conversación
    continúa con todo el contexto. La lista se muta en el sitio.
    Si no se pasa nada, se crea una conversación nueva.
    """
    cliente = obtener_cliente_groq()

    if verbose:
        print("\n" + "🐈" * 30)
        print("CAT 2.0 - Cazando información académica...")
        print("🐈" * 30 + "\n")

    if mensajes is None:
        mensajes = [{"role": "system", "content": SYSTEM_PROMPT_CAT}]
    mensajes.append({"role": "user", "content": pregunta_usuario})

    herramientas_usadas = []   # herramientas llamadas en este turno

    for paso in range(1, max_pasos + 1):
        if verbose:
            print(f"\n[Paso {paso}] 🐾 CAT está en movimiento...")

        try:
            respuesta = cliente.chat.completions.create(
                model=MODELO,
                messages=mensajes,
                temperature=0
            )
            salida = respuesta.choices[0].message.content
        except Exception as e:
            # Invalida el cliente por si la key es incorrecta,
            # así el siguiente intento la relee del entorno.
            global _cliente, _api_key_en_uso
            _cliente = None
            _api_key_en_uso = None
            return f"❌ Error al comunicarse con Groq: {e}"

        decision = extraer_json(salida)

        # ── El LLM no devolvió JSON válido ──────────────────────────────
        # En lugar de devolver el texto en bruto (que aparecería como una
        # "explicación genérica"), enviamos una corrección y reintentamos.
        if decision is None:
            if verbose:
                print(f"⚠️  Paso {paso}: respuesta sin formato JSON. Enviando corrección...")
                print(f"    Fragmento: {salida[:200]!r}")
            mensajes.append({"role": "assistant", "content": salida})
            mensajes.append({
                "role": "user",
                "content": (
                    "ERROR DE FORMATO: tu respuesta anterior no era JSON válido. "
                    "Responde ÚNICAMENTE con un objeto JSON, sin ningún texto antes o después. "
                    'Ejemplo correcto: {"accion": "usar_herramienta", '
                    '"herramienta": "buscar_semantic_scholar", '
                    '"argumento": {"query": "metalurgia Edad del Bronce", "max_results": 10}}'
                )
            })
            continue   # reintenta sin consumir el paso como resultado

        mensajes.append({"role": "assistant", "content": salida})
        accion = decision.get("accion")

        # ── Quiere responder ─────────────────────────────────────────────
        if accion == "responder":
            if verbose:
                usadas = ', '.join(herramientas_usadas) if herramientas_usadas else "ninguna"
                print(f"✅ CAT responde en el paso {paso} (herramientas usadas: {usadas})")
            return decision.get("respuesta", "Sin respuesta")

        # ── Quiere usar una herramienta ──────────────────────────────────
        elif accion == "usar_herramienta":
            nombre = decision.get("herramienta")
            argumento = decision.get("argumento", {})

            if verbose:
                print(f"🔧 CAT usa: {nombre}")
                print(f"   Argumento: {argumento}")

            funcion = HERRAMIENTAS_CAT.get(nombre)

            if funcion is None:
                resultado = f"Error: herramienta '{nombre}' no existe. Herramientas disponibles: {list(HERRAMIENTAS_CAT.keys())}"
            else:
                try:
                    if nombre in ("buscar_semantic_scholar", "buscar_openalex", "buscar_en_memoria"):
                        resultado = funcion(
                            query=argumento.get("query", ""),
                            max_results=argumento.get("max_results", 10)
                        )
                    elif nombre == "exportar_resultados":
                        resultado = funcion(
                            formato=argumento.get("formato", "txt"),
                            data=argumento.get("data", {}),
                            filename=argumento.get("filename", "CAT_Informe")
                        )
                    else:
                        resultado = f"Error: herramienta '{nombre}' no implementada"
                except Exception as e:
                    resultado = f"Error al ejecutar '{nombre}': {e}"

            herramientas_usadas.append(nombre)

            if verbose:
                print(f"   → {str(resultado)[:200]}...")

            mensajes.append({
                "role": "user",
                "content": f"Resultado de {nombre}: {resultado}"
            })

        else:
            return f"Acción no reconocida: {accion}"

    return "Límite de pasos alcanzado sin respuesta definitiva"


# =====================================================
# PUNTO DE ENTRADA (CLI)
# =====================================================
if __name__ == "__main__":
    if not os.environ.get("GROQ_API_KEY"):
        os.environ["GROQ_API_KEY"] = limpiar_clave(getpass("Ingresa tu API key de Groq: "))

    print("=" * 60)
    print("CAT 2.0 - búsqueda académica")
    print("Escribe 'salir' para terminar la conversación.")
    print("=" * 60)

    historial = [{"role": "system", "content": SYSTEM_PROMPT_CAT}]

    while True:
        consulta = input("\n👤 Tú: ").strip()
        if not consulta:
            continue
        if consulta.lower() in ("salir", "exit", "quit"):
            print("\n🐈 ¡Hasta la próxima caza!")
            break

        resultado = agente_cat_20(consulta, mensajes=historial, max_pasos=8, verbose=True)

        print("\n" + "=" * 60)
        print("🐈 CAT:")
        print("=" * 60)
        print(resultado)

"""
app2.py - Interfaz Streamlit para CAT (Catálogo Academia Todolobusca).

Ejecutar con:
    streamlit run app2.py

Assets opcionales:
    assets/logo.png    -> logo en la cabecera (derecha)
    assets/gato_*.jpg  -> fotos para la galería (se usan solo las 3 primeras)
"""

import os
import json
import glob
import base64
import datetime

import streamlit as st

from main_CAT import agente_cat_20, SYSTEM_PROMPT_CAT
from tools import exportar_resultados

RUTA_ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")


def _buscar_logo():
    candidatos = sorted(glob.glob(os.path.join(RUTA_ASSETS, "logo*")))
    return candidatos[0] if candidatos else None


RUTA_LOGO = _buscar_logo()

# ─────────────────────────────────────────────────────────
# CONFIGURACIÓN DE PÁGINA
# ─────────────────────────────────────────────────────────
st.set_page_config(
    page_title="CAT - Cazador Académico",
    page_icon="🐈‍⬛",
    layout="wide",
)

# ─────────────────────────────────────────────────────────
# CSS
# ─────────────────────────────────────────────────────────
st.markdown("""
<style>
/* ── Fuente manuscrita legible ── */
@import url('https://fonts.googleapis.com/css2?family=Caveat:wght@400;600;700&display=swap');

html, body {
    font-family: 'Caveat', cursive !important;
    font-size: 190%;
    font-weight: 700;
}

/* ── Eliminar franja blanca superior ── */
header[data-testid="stHeader"] { height: 0 !important; visibility: hidden; }
#MainMenu { visibility: hidden; }
.block-container {
    padding-top: 0.4rem !important;
    padding-bottom: 1rem;
    max-width: 1250px;
    margin: 0 auto;
}

/* ── Fondo ocre con textura cartón / grietas ── */
.stApp {
    background-color: #e0ca8a;
    background-image:
        repeating-linear-gradient(
            1deg,
            transparent 0px, transparent 3px,
            rgba(160,110,30,0.07) 3px, rgba(160,110,30,0.07) 4px,
            transparent 4px, transparent 8px
        ),
        repeating-linear-gradient(
            -12deg,
            transparent 0px, transparent 85px,
            rgba(90,50,10,0.08) 85px, rgba(90,50,10,0.08) 87px,
            transparent 87px, transparent 250px
        ),
        repeating-linear-gradient(
            22deg,
            transparent 0px, transparent 140px,
            rgba(70,35,5,0.06) 140px, rgba(70,35,5,0.06) 142px,
            transparent 142px, transparent 350px
        );
}

/* ── Sidebar: ocre más oscuro ── */
section[data-testid="stSidebar"],
section[data-testid="stSidebar"] > div:first-child {
    width: 300px !important;
    min-width: 300px !important;
    max-width: 300px !important;
    background-color: #ccaa5a !important;
    background-image:
        repeating-linear-gradient(
            1deg,
            transparent 0px, transparent 3px,
            rgba(100,65,10,0.1) 3px, rgba(100,65,10,0.1) 4px,
            transparent 4px, transparent 8px
        ) !important;
}

/* ── Todos los botones: ocre arena suave ── */
.stButton > button {
    background-color: #c8a97e;
    color: #3d2b1f;
    border: 1.5px solid #a8845a;
    padding: 0.4rem 1rem;
    transition: all 0.2s;
    min-height: 3.2em;
    white-space: normal;
    line-height: 1.2;
    font-family: 'Caveat', cursive !important;
    font-size: 1rem;
    font-weight: 700;
    border-radius: 8px;
}
.stButton > button:hover {
    background-color: #b8905f;
    border-color: #8b6040;
    transform: scale(1.02);
}

/* Botón "Cazar" sin salto de línea */
[data-testid="stBaseButton-primary"] {
    white-space: nowrap !important;
    padding-left: 0.2rem !important;
    padding-right: 0.2rem !important;
    text-align: center !important;
}

/* ── Estado CAT ── */
.cat-status {
    background-color: rgba(210,185,120,0.45);
    padding: 0.5rem 0.8rem;
    border-radius: 10px;
    border-left: 4px solid #8b4513;
    margin: 0.4rem 0;
}

/* ── Encabezados ── */
h1, h2, h3 {
    color: #3d2b1f !important;
    font-weight: 700 !important;
    font-family: 'Caveat', cursive !important;
}

/* ── Texto de contenido ──
   Se omiten span y div: Streamlit usa span con Material Symbols Rounded
   para los iconos de expanders; sobreescribirlo muestra "arrow" en texto. */
p, li, label, .stMarkdown {
    font-family: 'Caveat', cursive !important;
    font-weight: 700;
}

/* ── Caption ── */
.stCaption, small {
    color: #5c3d1e !important;
    font-weight: 700 !important;
    font-family: 'Caveat', cursive !important;
}

/* ── Inputs ── */
.stTextInput > div > div > input {
    font-family: 'Caveat', cursive !important;
    font-size: 1.1rem;
    background-color: #fdf6e3;
    border: 1.5px solid #a8845a;
    color: #3d2b1f;
}

/* ── Expanders ── */
.streamlit-expanderHeader {
    font-family: 'Caveat', cursive !important;
    color: #3d2b1f !important;
    font-weight: 700 !important;
}
</style>
""", unsafe_allow_html=True)

# ─────────────────────────────────────────────────────────
# ESTADO DE SESIÓN
# ─────────────────────────────────────────────────────────
if "historial_chat" not in st.session_state:
    st.session_state.historial_chat = [{"role": "system", "content": SYSTEM_PROMPT_CAT}]
if "historial_ui" not in st.session_state:
    st.session_state.historial_ui = []
if "resultado_actual" not in st.session_state:
    st.session_state.resultado_actual = None
if "estado" not in st.session_state:
    st.session_state.estado = "acecho"
if "cazar_presionado" not in st.session_state:
    st.session_state.cazar_presionado = False

ESTADOS = {
    "acecho":  ("#5c3d1e", "🐈‍⬛ CAT está al acecho... esperando tu consulta"),
    "cazando": ("#c85000", "🐈‍⬛ CAT está cazando... olfateando información"),
    "presa":   ("#2d6e3e", "🐈‍⬛ ¡CAT ha cazado una presa! 🐭"),
}


def mostrar_estado():
    color, texto = ESTADOS[st.session_state.estado]
    st.markdown(f"""
    <div class="cat-status" style="border-left-color:{color};">
        <span style="font-weight:700;color:{color};font-family:Caveat,cursive;">🐾 {texto}</span>
    </div>
    """, unsafe_allow_html=True)


def _usar_ejemplo(texto):
    st.session_state.query_input = texto
    st.session_state.disparar_busqueda = True


def _reiniciar_conversacion():
    st.session_state.historial_chat = [{"role": "system", "content": SYSTEM_PROMPT_CAT}]
    st.session_state.historial_ui = []
    st.session_state.resultado_actual = None
    st.session_state.estado = "acecho"


# ─────────────────────────────────────────────────────────
# BARRA LATERAL
# ─────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### ⚙️ Configuración")

    if os.environ.get("GROQ_API_KEY"):
        st.success("✅ API key de Groq cargada")
        etiqueta_groq = "Cambiar API key de Groq"
    else:
        etiqueta_groq = "API key de Groq (obligatoria)"

    groq_key = st.text_input(etiqueta_groq, type="password", key="groq_api_key_input")
    if groq_key:
        os.environ["GROQ_API_KEY"] = groq_key

    with st.expander("Avanzado (opcional, sube los límites de petición)"):
        email = st.text_input("Email de contacto (OpenAlex)", key="email_contacto_input")
        if email:
            os.environ["EMAIL_CONTACTO"] = email

        openalex_key = st.text_input("API key de OpenAlex", type="password", key="openalex_key_input")
        if openalex_key:
            os.environ["OPENALEX_API_KEY"] = openalex_key

        ss_key = st.text_input("API key de Semantic Scholar", type="password", key="ss_key_input")
        if ss_key:
            os.environ["SEMANTIC_SCHOLAR_API_KEY"] = ss_key

    st.markdown("---")
    if st.button("🔄 Nueva conversación", use_container_width=True):
        _reiniciar_conversacion()
        st.rerun()

# ─────────────────────────────────────────────────────────
# CABECERA: buscador (izquierda) + logo (derecha)
# ─────────────────────────────────────────────────────────
col_busq, col_logo = st.columns([3, 2])

with col_logo:
    if RUTA_LOGO:
        st.image(RUTA_LOGO, use_container_width=True)
    else:
        st.markdown("""
        <div style="text-align:center;padding:1.5rem 0;">
            <span style="font-size:2.5rem;font-weight:700;color:#3d2b1f;
                         font-family:Caveat,cursive;">🐈‍⬛ CAT</span>
            <p style="color:#5c3d1e;font-style:italic;font-family:Caveat,cursive;
                      margin-top:0.3rem;">"Siempre al acecho de la información"</p>
        </div>
        """, unsafe_allow_html=True)

with col_busq:
    st.markdown("### 🔍 ¿Qué quieres cazar?")
    c_inp, c_btn = st.columns([3, 1])
    with c_inp:
        query = st.text_input(
            "Consulta",
            key="query_input",
            placeholder="Ej: metalurgia Edad del Bronce Península Ibérica",
            label_visibility="collapsed",
        )
    with c_btn:
        def _trigger_caza():
            st.session_state.cazar_presionado = True

        st.button("🐾 Cazar", type="primary", use_container_width=True, on_click=_trigger_caza)
    mostrar_estado()

# ─────────────────────────────────────────────────────────
# BÚSQUEDAS RÁPIDAS: 2 filas × 4 columnas
# ─────────────────────────────────────────────────────────
st.markdown(
    "<p style='font-weight:700;color:#3d2b1f;font-family:Caveat,cursive;"
    "margin:0.3rem 0 0.1rem 0;'>🐾 Búsquedas rápidas:</p>",
    unsafe_allow_html=True,
)
ejemplos = [
    "Arqueología y excavación", "Metales",    "Cerámica",                "Vidrio",
    "Lítica",                   "Osteología", "Semillas y Paleobotánica", "Técnicas Arqueométricas",
]
for fila in (ejemplos[:4], ejemplos[4:]):
    cols = st.columns(4)
    for col, ejemplo in zip(cols, fila):
        with col:
            st.button(
                f"🐾 {ejemplo}",
                key=f"ej_{ejemplo}",
                on_click=_usar_ejemplo,
                args=(ejemplo,),
                use_container_width=True,
            )

# ─────────────────────────────────────────────────────────
# EJECUTAR LA CAZA
# ─────────────────────────────────────────────────────────
if st.session_state.cazar_presionado and query.strip():
    st.session_state.cazar_presionado = False

    if not os.environ.get("GROQ_API_KEY"):
        st.error("🐈‍⬛ CAT necesita una API key de Groq para cazar. Introdúcela en la barra lateral.")
    else:
        st.session_state.estado = "cazando"
        with st.spinner("🐈‍⬛ CAT está rastreando..."):
            try:
                respuesta = agente_cat_20(
                    query,
                    mensajes=st.session_state.historial_chat,
                    verbose=False,
                )
            except Exception as e:
                respuesta = f"❌ Error al cazar: {e}"

        st.session_state.estado = "presa"
        st.session_state.resultado_actual = {
            "query": query,
            "resultado": respuesta,
            "timestamp": datetime.datetime.now().strftime("%H:%M:%S"),
        }
        st.session_state.historial_ui.append(st.session_state.resultado_actual)
        st.toast("¡Presa capturada!", icon="🐭")
        st.rerun()

# ─────────────────────────────────────────────────────────
# RESULTADO
# ─────────────────────────────────────────────────────────
if st.session_state.resultado_actual:
    st.markdown("---")
    st.markdown("### 🐭 Presa capturada")

    with st.expander("📄 Ver resultado", expanded=True):
        st.markdown(st.session_state.resultado_actual["resultado"])

    with st.expander("📋 Copiar texto sin formato"):
        st.code(st.session_state.resultado_actual["resultado"], language=None)

    if st.button("📥 Depositar en Descargas (.txt)"):
        nombre_archivo = f"CAT_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}"
        salida = json.loads(exportar_resultados(
            "txt",
            st.session_state.resultado_actual["resultado"],
            filename=nombre_archivo,
        ))
        if "archivo" in salida:
            st.toast("CAT depositó su presa a tus pies", icon="🐈‍⬛")
            st.success(f"✅ Guardado en: {salida['archivo']}")
        else:
            st.error(salida.get("error", "No se pudo exportar"))

# ─────────────────────────────────────────────────────────
# HISTORIAL DE CAZAS
# ─────────────────────────────────────────────────────────
if st.session_state.historial_ui:
    st.markdown("---")
    st.markdown("### 📜 Historial de cazas")

    for i, item in enumerate(reversed(st.session_state.historial_ui[-5:])):
        col1, col2, col3 = st.columns([3, 1, 1])
        with col1:
            st.caption(f"🐾 {item['query'][:60]}")
        with col2:
            st.caption(f"🕐 {item['timestamp']}")
        with col3:
            if st.button("Ver", key=f"hist_{i}"):
                st.session_state.resultado_actual = item
                st.session_state.estado = "presa"
                st.rerun()

    if len(st.session_state.historial_ui) > 5:
        st.caption(f"Y {len(st.session_state.historial_ui) - 5} más en esta sesión...")

# ─────────────────────────────────────────────────────────
# GALERÍA: foto 1 grande (derecha) · fotos 2+3 apiladas (izquierda)
# ─────────────────────────────────────────────────────────
fotos_gato = sorted(
    glob.glob(os.path.join(RUTA_ASSETS, "gato_*.jpg"))
    + glob.glob(os.path.join(RUTA_ASSETS, "gato_*.jpeg"))
    + glob.glob(os.path.join(RUTA_ASSETS, "gato_*.png"))
)[:3]

if fotos_gato:
    st.markdown("---")
    with st.expander("📸 La verdadera CAT (la inspiración)"):
        if len(fotos_gato) >= 3:
            def _img_b64(path):
                ext = path.rsplit(".", 1)[-1].lower()
                mime = "jpeg" if ext in ("jpg", "jpeg") else ext
                with open(path, "rb") as f:
                    return f"data:image/{mime};base64,{base64.b64encode(f.read()).decode()}"

            srcs = [_img_b64(f) for f in fotos_gato]
            st.markdown(f"""
            <div style="
                display: grid;
                grid-template-columns: 1fr 2fr;
                grid-template-rows: 220px 220px;
                gap: 8px;
                margin: 8px 0;
            ">
                <img src="{srcs[1]}"
                     style="width:100%;height:220px;object-fit:cover;
                            border-radius:8px;grid-column:1;grid-row:1;">
                <img src="{srcs[2]}"
                     style="width:100%;height:220px;object-fit:cover;
                            border-radius:8px;grid-column:1;grid-row:2;">
                <img src="{srcs[0]}"
                     style="width:100%;height:448px;object-fit:cover;
                            border-radius:8px;grid-column:2;grid-row:1/3;">
            </div>
            """, unsafe_allow_html=True)
        else:
            cols_fotos = st.columns(len(fotos_gato))
            for col, foto in zip(cols_fotos, fotos_gato):
                with col:
                    st.image(foto, use_container_width=True)

# ─────────────────────────────────────────────────────────
# PIE DE PÁGINA
# ─────────────────────────────────────────────────────────
st.markdown("---")
st.markdown(
    "<p style='font-size:0.75rem;color:#5c3d1e;font-weight:700;"
    "font-family:Caveat,cursive;text-align:center;'>"
    "🐈‍⬛ <b>CAT · Cazador Académico</b> · Groq + Semantic Scholar + OpenAlex + memoria RAG"
    "</p>",
    unsafe_allow_html=True,
)

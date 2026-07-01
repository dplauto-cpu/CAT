# 🐈‍⬛ CAT — Catálogo Academia Todolobusca

**CAT** es un agente de búsqueda académica especializado en arqueología. Busca artículos científicos reales en [Semantic Scholar](https://www.semanticscholar.org/) y [OpenAlex](https://openalex.org/), guarda lo encontrado en una memoria local con RAG (ChromaDB) y presenta los resultados con título, autores, año y enlace. Tiene interfaz Streamlit y también funciona desde el terminal o en un notebook de Jupyter.

> *"Como un gato, olfatea y caza información académica con elegancia y precisión."*

---

## Arquitectura

![Diagrama de flujo de CAT](flujo_CAT.png)

CAT sigue un bucle **ReAct** (Razona → Actúa → Observa):

1. El LLM (Llama 3.3 70B vía Groq) decide qué herramienta usar.
2. Llama a la herramienta y recibe los resultados.
3. Repite hasta que tiene suficiente información para responder.

### Herramientas disponibles

| Herramienta | Fuente | Notas |
|---|---|---|
| `buscar_semantic_scholar` | [Semantic Scholar API](https://api.semanticscholar.org/) | Búsqueda principal; API key opcional pero recomendada |
| `buscar_openalex` | [OpenAlex API](https://api.openalex.org/) | Fallback automático; mayor cobertura |
| `buscar_en_memoria` | ChromaDB local | Recupera papers ya encontrados por similitud semántica |
| `exportar_resultados` | Local | Guarda resultados en `~/Downloads/` como `.txt` |

---

## Estructura del proyecto

```
CAT/
├── app2.py             # Interfaz Streamlit
├── main_CAT.py         # Bucle ReAct del agente (CLI + importable)
├── tools.py            # Herramientas de búsqueda y exportación
├── memoria.py          # Memoria RAG con ChromaDB
├── CAT_2.0.ipynb       # Notebook autocontenido (todo en uno)
├── flujo_CAT.png       # Diagrama de arquitectura
├── assets/
│   ├── logo.png        # Logo opcional (aparece en la cabecera)
│   ├── gato_1.jpg      # Fotos de la inspiradora del proyecto
│   ├── gato_2.jpg
│   └── gato_3.jpg
└── memoria_cat_db/     # Base de datos ChromaDB (se crea al ejecutar)
```

---

## Instalación

```bash
pip install groq requests pandas chromadb streamlit
```

---

## API keys

Solo **Groq es obligatoria**. Las demás son opcionales pero elevan los límites de petición:

| Servicio | Obligatoria | Cómo obtenerla |
|---|---|---|
| [Groq](https://console.groq.com/) | ✅ Sí | Registro gratuito |
| [Semantic Scholar](https://www.semanticscholar.org/product/api) | No | Formulario sin tarjeta |
| [OpenAlex](https://openalex.org/settings/api-key) | No | Registro gratuito |

Configura las claves como variables de entorno antes de ejecutar:

```bash
# Windows (PowerShell)
$env:GROQ_API_KEY = "tu_clave"

# Linux / macOS
export GROQ_API_KEY="tu_clave"
```

O introdúcelas directamente en la barra lateral de la app Streamlit.

---

## Uso

### Streamlit (interfaz gráfica)

```bash
streamlit run app2.py
```

Escribe tu consulta o usa uno de los 8 bloques temáticos de búsqueda rápida:

**Arqueología y excavación · Metales · Cerámica · Vidrio**
**Lítica · Osteología · Semillas y Paleobotánica · Técnicas Arqueométricas**

### Terminal (CLI)

```bash
python main_CAT.py
```

El agente pide la consulta de forma interactiva y mantiene el contexto de la conversación entre turnos.

### Notebook

Abre `CAT_2.0.ipynb` en Jupyter o Google Colab. El notebook es autocontenido: incluye todas las funciones y una celda de prueba al final.

---

## Ejemplo de respuesta

```
📄 Can Mur (Barcelona): crisoles con sistema de prensión y la metalurgia
   de la Edad del Bronce en el nordeste de la Península Ibérica (2019)
👤 J. López Cachero, A. Rovira Hortalà
🔗 https://api.semanticscholar.org/paper/...
🔓 Acceso abierto: sí
```

---

## Tecnologías

- **LLM**: `llama-3.3-70b-versatile` vía [Groq](https://groq.com/)
- **Búsqueda académica**: Semantic Scholar · OpenAlex
- **Memoria RAG**: [ChromaDB](https://www.trychroma.com/) + embeddings `all-MiniLM-L6-v2`
- **Interfaz**: [Streamlit](https://streamlit.io/)
- **Fuente**: [Caveat](https://fonts.google.com/specimen/Caveat) (Google Fonts)

---

*Proyecto desarrollado como parte del Bootcamp de Data Science — Vitoria-Gasteiz, 2026.*

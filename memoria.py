"""
memoria.py - Memoria a largo plazo de CAT (RAG con ChromaDB).

Cada vez que buscar_semantic_scholar o buscar_openalex encuentran
resultados, tools.py los guarda aquí como embeddings (título + abstract).
La herramienta buscar_en_memoria permite recuperarlos después por
similitud semántica, sin volver a llamar a ninguna API externa.

La base de datos es local y persistente (carpeta memoria_cat_db/ junto a
este archivo). La primera vez que se use, ChromaDB descarga un modelo de
embeddings local (~80MB, una sola vez, requiere internet); a partir de ahí
funciona sin conexión ni API key.
"""

import os
import hashlib

import chromadb

_RUTA_DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "memoria_cat_db")
_NOMBRE_COLECCION = "papers_cat"

_cliente_chroma = None
_coleccion = None


def _obtener_coleccion():
    """
    Inicializa ChromaDB de forma perezosa: solo en el primer uso real, no
    al importar este módulo. Así, quien importe memoria.py (p.ej. una app
    de Streamlit) no paga el coste de arrancar la base de datos hasta que
    de verdad se necesita.
    """
    global _cliente_chroma, _coleccion
    if _coleccion is None:
        _cliente_chroma = chromadb.PersistentClient(path=_RUTA_DB)
        _coleccion = _cliente_chroma.get_or_create_collection(name=_NOMBRE_COLECCION)
    return _coleccion


def _id_estable(resultado):
    """Genera un id único y estable para no duplicar el mismo paper si se vuelve a encontrar."""
    base = resultado.get("doi") or resultado.get("url") or resultado.get("titulo") or ""
    return hashlib.md5(base.encode("utf-8")).hexdigest()


def guardar_resultados_en_memoria(resultados, fuente):
    """
    Guarda una lista de resultados de búsqueda (con la misma forma que
    devuelven buscar_semantic_scholar / buscar_openalex) en la memoria a
    largo plazo. Nunca lanza excepción hacia fuera: la memoria es un
    extra, y un fallo aquí no debe tirar abajo una búsqueda que sí ha
    funcionado.
    """
    if not resultados:
        return

    try:
        coleccion = _obtener_coleccion()

        ids, documentos, metadatas = [], [], []
        for r in resultados:
            titulo = r.get("titulo") or ""
            abstract = r.get("abstract") or ""
            if not titulo and not abstract:
                continue

            ids.append(_id_estable(r))
            documentos.append(f"{titulo}. {abstract}".strip())
            metadatas.append({
                "titulo": titulo,
                "autores": r.get("autores") or "",
                "anio": r.get("anio") if isinstance(r.get("anio"), int) else 0,
                "url": r.get("url") or "",
                "doi": r.get("doi") or "",
                "fuente": fuente,
            })

        if ids:
            coleccion.upsert(ids=ids, documents=documentos, metadatas=metadatas)
    except Exception as e:
        print(f"   ⚠️ No se pudo guardar en memoria: {e}")


def buscar_en_memoria(query, max_results=5):
    """
    Busca en la memoria a largo plazo (papers ya encontrados antes) por
    similitud semántica. Devuelve una lista de dicts con la misma forma
    que buscar_semantic_scholar/buscar_openalex (sin "abstract" completo,
    para no inflar de más lo que se reenvía al LLM).
    """
    try:
        coleccion = _obtener_coleccion()
        total = coleccion.count()
        if total == 0:
            return []

        resultado = coleccion.query(
            query_texts=[query],
            n_results=min(max_results, total)
        )

        salida = []
        for m in resultado.get("metadatas", [[]])[0]:
            salida.append({
                "titulo": m.get("titulo"),
                "autores": m.get("autores"),
                "anio": m.get("anio"),
                "url": m.get("url"),
                "doi": m.get("doi"),
                "fuente": m.get("fuente"),
            })
        return salida
    except Exception as e:
        print(f"   ⚠️ Error consultando memoria: {e}")
        return []

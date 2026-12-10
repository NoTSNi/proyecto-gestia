"""GESTIA Web - Extracción de datos de factura con IA (Fase 2.7).

Flujo: el cliente sube un PDF o imagen de factura en el portal → se extraen
los campos (emisor, NIF, fecha, nº, concepto, base, IVA, total) con Gemini
y se proponen al cliente para que *valide y corrija*.

Principios: el agente propone, la asesoría/cliente decide. La extracción es
una SUGERENCIA, nunca un registro automático sin validación humana. Sin clave
Gemini o si la API falla, se devuelve partial/empty y el formulario queda
vacío (flujo manual normal, sin romper).
"""

from __future__ import annotations

import json
import re
from io import BytesIO
from pathlib import Path

CAMPO_JSON = ("emisor", "nif_emisor", "fecha_factura", "numero", "concepto",
              "base", "iva", "total")


def _limpiar_csv(v: str) -> str:
    return re.sub(r"[.,]00$", "", (v or "").strip())


def _campos_desde_texto(texto: str) -> dict:
    """Campos de las líneas extraídas con el formato del LLM:
    Devuelve {campo: valor} o parcial. Nunca lanza."""
    datos = {}
    texto = texto.strip()
    # Si el LLM devolvió JSON, parsearlo
    m = re.search(r"\{.*\}", texto, re.S)
    if m:
        try:
            j = json.loads(m.group(0))
            for c in CAMPO_JSON:
                v = j.get(c)
                if v is not None:
                    datos[c] = str(v)
            return datos
        except Exception:
            pass
    # Fallback: líneas "campo: valor"
    for linea in texto.splitlines():
        for campo in CAMPO_JSON:
            if campo in linea.lower():
                partes = linea.split(":", 1)
                if len(partes) == 2:
                    datos[campo] = partes[1].strip()
    if datos.get("categoria"):
        cat = datos["categoria"].strip().lower()
        datos["categoria"] = next((c for c in CATEGORIAS if c in cat), "otros")
    return datos


async def extraer_factura_imagen(llm, contenido: bytes, mime: str) -> dict:
    """Extrae campos de una imagen de factura con Gemini (visión)."""
    prompt = (
        "Esta es una FACTURA. Extrae sus datos y responde SOLO con un JSON con "
        'estas claves: "emisor", "nif_emisor", "fecha_factura" (YYYY-MM-DD), '
        '"numero", "concepto", "base" (importe sin IVA), "iva" (importe del IVA), '
        '"total" (base+IVA), "categoria" (una de: transporte, hosteleria, oficina, tecnologia, suministros, marketing, formacion, seguros, profesionales u otros). Si un dato no existe, usa "". No añadas texto fuera del JSON.'
    )
    texto = await llm.ver_imagen(
        "Eres un extractor de datos de facturas español.",
        prompt, imagen_bytes=contenido, mime=mime, max_tokens=400,
    )
    if not texto:
        return {}
    return _campos_desde_texto(texto)


async def extraer_factura_pdf(llm, contenido: bytes) -> dict:
    """Extrae el texto del PDF (pypdf) y pide a Gemini los campos."""
    from pypdf import PdfReader
    try:
        reader = PdfReader(BytesIO(contenido))
        texto = "\n".join((p.extract_text() or "") for p in reader.pages)
    except Exception:
        return {}
    if not texto.strip():
        return {}
    system = (
        "Eres un extractor de datos de facturas español. Del texto proporcionado, "
        'responde SOLO con JSON: {"emisor","nif_emisor","fecha_factura"(YYYY-MM-DD),'
        '"numero","concepto","base","iva","total","categoria" (una de: transporte, hosteleria, oficina, tecnologia, suministros, marketing, formacion, seguros, profesionales u otros)}. Usa "" si falta. Sin texto extra.'
    )
    texto_abreviado = texto[:8000]
    resp = await llm.completar(system, f"TEXTO DE LA FACTURA:\n{texto_abreviado}",
                               max_tokens=400, temperatura=0.0)
    if not resp:
        return {}
    return _campos_desde_texto(resp)


async def extraer_factura(contenido: bytes, mime: str) -> dict:
    """Punto de entrada: decide entre imagen o PDF y devuelve los campos."""
    from agents.llm_client import LLM
    if not LLM.disponible or LLM.provider != "gemini":
        return {}
    if mime in ("application/pdf",):
        return await extraer_factura_pdf(LLM, contenido)
    if mime in ("image/png", "image/jpeg", "image/jpg", "image/webp"):
        return await extraer_factura_imagen(LLM, contenido, mime)
    return {}
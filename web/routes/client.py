"""GESTIA Web - Rutas del Portal Cliente (multi-tenant)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from web import database
from web.security import get_current_user, require_roles
from web.services.advisory import consultar_gestia

router = APIRouter()

# Roles de cliente (y asesor con acceso a los portales de sus clientes)
CLIENT_ROLES = ("cliente_titular", "cliente_empleado", "superadmin", "admin_asesoria",
                "asesor_contable", "asesor_mercantil", "asesor_administrativo", "asesor_personal")


def _initials(name: str) -> str:
    parts = [p for p in name.split() if p]
    if not parts:
        return "??"
    return "".join(p[0].upper() for p in parts[:2])


def _role_label(rol: str) -> str:
    from web.security import role_label
    return role_label(rol)


async def _get_tenant_or_401(request: Request):
    """Carga la empresa del usuario autenticado."""
    user = await get_current_user(request)
    tenant_id = user.get("tenant_id")
    if not tenant_id:
        raise HTTPException(status_code=404, detail="Usuario sin empresa asignada")
    empresa = await database.get_empresa(tenant_id)
    if not empresa:
        raise HTTPException(status_code=404, detail="Empresa no encontrada")
    return user, empresa


@router.get("/miperfil", response_class=HTMLResponse)
async def mi_perfil(request: Request):
    """El cliente ve y edita sus datos de contacto."""
    user, empresa = await _get_tenant_or_401(request)
    return await request.app.state.render_template(
        "client_miperfil.html",
        {
            "request": request, "user": user, "empresa": empresa,
            "user_initials": _initials(empresa["nombre"]),
            "user_name": empresa["nombre"], "user_role": _role_label(user["rol"]),
            "rol": user["rol"],
        },
    )


@router.post("/miperfil", response_class=HTMLResponse)
async def actualizar_mi_perfil(request: Request):
    """Guarda los datos de contacto modificados por el cliente."""
    from fastapi import Form
    user, empresa = await _get_tenant_or_401(request)
    form = await request.form()
    datos = {
        "nombre": empresa["nombre"],
        "nif": empresa["nif"],
        "email_contacto": str(form.get("email_contacto") or "").strip() or None,
        "telefono": str(form.get("telefono") or "").strip() or None,
        "movil": str(form.get("movil") or "").strip() or None,
        "whatsapp": str(form.get("whatsapp") or "").strip() or None,
        "web": str(form.get("web") or "").strip() or None,
        "direccion": str(form.get("direccion") or "").strip() or None,
        "municipio": str(form.get("municipio") or "").strip() or None,
        "provincia": str(form.get("provincia") or "").strip() or None,
    }
    await database.actualizar_empresa(empresa["id"], datos)
    return RedirectResponse(url="/client/miperfil?ok=guardado", status_code=303)


@router.get("/dispositivos", response_class=HTMLResponse)
async def mis_dispositivos(request: Request):
    """Lista de dispositivos confiados del usuario + revocación individual."""
    user, empresa = await _get_tenant_or_401(request)
    dispositivos = await database.listar_dispositivos(user["id"])
    return await request.app.state.render_template(
        "client_dispositivos.html",
        {
            "request": request, "user": user, "empresa": empresa,
            "user_initials": _initials(empresa["nombre"]),
            "user_name": empresa["nombre"], "user_role": _role_label(user["rol"]),
            "dispositivos": dispositivos, "rol": user["rol"],
        },
    )


@router.post("/dispositivos/revocar")
async def revocar_dispositivo(request: Request):
    from fastapi import Form
    user, empresa = await _get_tenant_or_401(request)
    form = await request.form()
    disp_id = str(form.get("id") or "").strip()
    if disp_id:
        await database.revocar_dispositivo(user["id"], disp_id)
    return RedirectResponse(url="/client/dispositivos?ok=revocado", status_code=303)


@router.get("/dashboard", response_class=HTMLResponse)
async def dashboard(request: Request):
    user, empresa = await _get_tenant_or_401(request)
    docs = await database.list_documentos(empresa["id"])
    notifs = await database.list_notificaciones(empresa["id"])
    return await request.app.state.render_template(
        "client_dashboard.html",
        {
            "request": request,
            "user": user,
            "empresa": empresa,
            "user_initials": _initials(empresa["nombre"]),
            "user_name": empresa["nombre"],
            "user_role": _role_label(user["rol"]),
            "documentos": docs,
            "notificaciones": notifs,
            "rol": user["rol"],
        },
    )


@router.get("/documentos", response_class=HTMLResponse)
async def documentos(request: Request):
    user, empresa = await _get_tenant_or_401(request)
    anio = request.query_params.get("anio")
    mes = request.query_params.get("mes")
    query = (request.query_params.get("q") or "").strip()
    if query:
        archivos = await database.buscar_archivos(empresa["id"], query)
    else:
        archivos = await database.list_archivos(empresa["id"], anio=anio, mes=mes)
    docs = await database.list_documentos(empresa["id"])
    grupos = await database.list_anios_meses(empresa["id"])
    return await request.app.state.render_template(
        "client_documentos.html",
        {
            "request": request, "user": user, "empresa": empresa,
            "user_initials": _initials(empresa["nombre"]),
            "user_name": empresa["nombre"], "user_role": _role_label(user["rol"]),
            "documentos": docs, "archivos": archivos, "grupos": grupos,
            "anio": anio, "mes": mes, "query": query, "rol": user["rol"],
        },
    )


@router.post("/documentos/subir")
async def subir_documento(request: Request):
    """Sube un documento: cuarentena + extracción + indexado (Fase D)."""
    from web.services.vault import ArchivoRechazado, ingestar_archivo

    user, empresa = await _get_tenant_or_401(request)
    form = await request.form()
    archivo = form.get("archivo")
    if archivo is None or not getattr(archivo, "filename", ""):
        return RedirectResponse(url="/client/documentos?error=sinarchivo", status_code=303)

    contenido = await archivo.read()
    try:
        await ingestar_archivo(
            tenant_id=empresa["id"],
            nombre_original=archivo.filename,
            contenido=contenido,
            subido_por=user["email"],
        )
    except ArchivoRechazado as e:
        return RedirectResponse(url=f"/client/documentos?error={e}", status_code=303)

    # Fase G: notificacion a n8n (automatizacion) - documento recibido.
    from web.services.comms import PORTAL
    await PORTAL.notificar_n8n(
        empresa["id"], "documento_recibido",
        {"archivo": archivo.filename, "cliente": empresa["nombre"], "tenant_id": empresa["id"]},
        usuario=user["email"],
    )
    # F1d: feedback visual en el portal del cliente + email de confirmación
    await database.crear_notificacion(
        empresa["id"],
        f"Documento recibido: {archivo.filename}",
        "Se ha guardado, verificado y clasificado correctamente.",
        tipo="documento",
    )
    destino = (empresa.get("email_contacto") or "").strip()
    if destino:
        await PORTAL.enviar_email(
            empresa["id"], destino,
            f"Documento recibido - {empresa['nombre']}",
            f"Hola, {empresa['nombre']}:\n\nHemos recibido y guardado el documento "
            f"'{archivo.filename}'. Está disponible en tu portal de GESTIA.\n\n— GESTIA",
            usuario=user["email"],
        )
    return RedirectResponse(url="/client/documentos?ok=subido", status_code=303)


@router.get("/documentos/{archivo_id}/ver")
async def ver_archivo(request: Request, archivo_id: str):
    """Muestra el archivo en el navegador (preview) — aislado por tenant."""
    from fastapi.responses import Response
    user, empresa = await _get_tenant_or_401(request)
    a = await database.get_archivo(empresa["id"], archivo_id)
    if not a:
        raise HTTPException(status_code=404, detail="Archivo no encontrado")
    from pathlib import Path as _Path
    p = _Path(__file__).resolve().parent.parent / a["ruta"]
    if not p.exists():
        return HTMLResponse("Archivo no disponible en disco.", status_code=404)
    contenido = p.read_bytes()
    mime = {
        "pdf": "application/pdf", "png": "image/png", "jpg": "image/jpeg",
        "txt": "text/plain; charset=utf-8", "csv": "text/csv; charset=utf-8",
    }.get(a["tipo"], "application/octet-stream")
    return Response(content=contenido, media_type=mime)


@router.get("/documentos/{archivo_id}/descargar")
async def descargar_archivo(request: Request, archivo_id: str):
    """Descarga el archivo original — aislado por tenant."""
    from fastapi.responses import Response
    user, empresa = await _get_tenant_or_401(request)
    a = await database.get_archivo(empresa["id"], archivo_id)
    if not a:
        raise HTTPException(status_code=404, detail="Archivo no encontrado")
    from pathlib import Path as _Path
    p = _Path(__file__).resolve().parent.parent / a["ruta"]
    if not p.exists():
        return HTMLResponse("Archivo no disponible en disco.", status_code=404)
    import urllib.parse
    nombre = urllib.parse.quote(a["nombre"])
    return Response(
        content=p.read_bytes(),
        media_type="application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename*=UTF-8\x27\x27{nombre}'},
    )


@router.get("/facturas", response_class=HTMLResponse)
async def facturas(request: Request):
    user, empresa = await _get_tenant_or_401(request)
    docs = await database.list_documentos(empresa["id"])
    facturas_old = [d for d in docs if d["tipo"] in ("factura_recibida", "factura_emitida")]
    pendientes = await database.list_facturas(empresa["id"], estado="pendiente_validacion")
    validadas = await database.list_facturas(empresa["id"], estado="validada")
    log = await database.list_log_validaciones(empresa["id"])
    return await request.app.state.render_template(
        "client_facturas.html",
        {
            "request": request, "user": user, "empresa": empresa,
            "user_initials": _initials(empresa["nombre"]),
            "user_name": empresa["nombre"], "user_role": _role_label(user["rol"]),
            "facturas": facturas_old, "pendientes": pendientes, "validadas": validadas,
            "log": log, "rol": user["rol"],
        },
    )


@router.post("/facturas/extraer")
async def extraer_datos_factura(request: Request):
    """Extrae los campos de una factura (PDF/imagen) con IA para pre-rellenar.

    Devuelve JSON {campos: {...}} o {campos: {}, error: "..."}. La sugerencia
    NO se registra: el cliente valida/corrige en el formulario y solo entonces
    se crea la factura (el agente propone, el cliente decide).
    """
    from fastapi.responses import JSONResponse
    from web.services.extraccion import extraer_factura
    from web.services.vault import _magic_bytes

    user, empresa = await _get_tenant_or_401(request)
    form = await request.form()
    archivo = form.get("archivo")
    if archivo is None or not getattr(archivo, "filename", ""):
        return JSONResponse({"campos": {}, "error": "sinarchivo"})

    contenido = await archivo.read()
    ext_real = _magic_bytes(contenido)
    mime = {"pdf": "application/pdf", "png": "image/png", "jpg": "image/jpeg"}.get(ext_real or "", "")
    if not mime:
        return JSONResponse({"campos": {}, "error": "tipo_no_soportado"})

    try:
        campos = await extraer_factura(contenido, mime)
        return JSONResponse({"campos": campos or {}, "ok": bool(campos)})
    except Exception as e:  # noqa: BLE001
        return JSONResponse({"campos": {}, "error": f"extraccion: {e}"})


@router.post("/facturas/subir")
async def subir_factura(request: Request):
    """Sube una factura manualmente (datos a validar por el cliente)."""
    user, empresa = await _get_tenant_or_401(request)
    form = await request.form()
    datos = {
        "emisor": str(form.get("emisor") or "").strip(),
        "nif_emisor": str(form.get("nif_emisor") or "").strip(),
        "fecha_factura": str(form.get("fecha_factura") or "").strip(),
        "numero": str(form.get("numero") or "").strip(),
        "concepto": str(form.get("concepto") or "").strip(),
        "base": str(form.get("base") or "").strip(),
        "iva": str(form.get("iva") or "").strip(),
        "total": str(form.get("total") or "").strip(),
    }
    if not datos.get("emisor") and not datos.get("concepto"):
        return RedirectResponse(url="/client/facturas?error=vacio", status_code=303)
    await database.crear_factura(
        empresa["id"], datos, creado_por=user["email"],
        archivo_original=str(form.get("archivo_nombre") or "").strip() or None,
    )
    # F1d: feedback visual en el portal del cliente
    await database.crear_notificacion(
        empresa["id"],
        f"Factura registrada de {datos.get('emisor') or 'proveedor'}",
        f"{datos.get('concepto') or 'Registro'} · Total {datos.get('total') or '—'} · pendiente de validación",
        tipo="factura",
    )
    return RedirectResponse(url="/client/facturas", status_code=303)


@router.post("/facturas/{factura_id}/validar")
async def validar_factura_route(request: Request, factura_id: str):
    """El cliente valida (o corrige y valida) una factura pendiente."""
    user, empresa = await _get_tenant_or_401(request)
    form = await request.form()
    # Campos que el cliente puede corregir antes de validar
    cambios = {}
    for campo in ("emisor", "nif_emisor", "fecha_factura", "numero", "concepto", "base", "iva", "total"):
        val = str(form.get(campo) or "").strip()
        if val:
            cambios[campo] = val
    await database.validar_factura(factura_id, empresa["id"], user["email"], cambios=cambios or None)
    # F1d: feedback de validación en el portal del cliente
    await database.crear_notificacion(
        empresa["id"],
        "Factura validada por ti",
        "Queda registrada como validada y disponible para tu asesoría.",
        tipo="factura",
    )
    return RedirectResponse(url="/client/facturas", status_code=303)


@router.get("/facturas/descargar")
async def descargar_excel(request: Request):
    """Descarga el Excel de la empresa (facturas + log)."""
    from fastapi.responses import Response
    user, empresa = await _get_tenant_or_401(request)
    contenido = await database.exportar_excel_empresa(empresa["id"])
    nombre = f"GESTIA_{empresa['nif']}.xlsx"
    return Response(
        content=contenido,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{nombre}"'},
    )


@router.get("/impuestos", response_class=HTMLResponse)
async def impuestos(request: Request):
    user, empresa = await _get_tenant_or_401(request)
    docs = await database.list_documentos(empresa["id"])
    imp = [d for d in docs if d["tipo"].startswith("modelo_")]
    return await request.app.state.render_template(
        "client_impuestos.html",
        {
            "request": request, "user": user, "empresa": empresa,
            "user_initials": _initials(empresa["nombre"]),
            "user_name": empresa["nombre"], "user_role": _role_label(user["rol"]),
            "impuestos": imp, "rol": user["rol"],
        },
    )


@router.get("/nominas", response_class=HTMLResponse)
async def nominas(request: Request):
    user, empresa = await _get_tenant_or_401(request)
    docs = await database.list_documentos(empresa["id"])
    nom = [d for d in docs if d["tipo"] in ("nomina", "tc1_tc2", "contrato_laboral")]
    return await request.app.state.render_template(
        "client_nominas.html",
        {
            "request": request, "user": user, "empresa": empresa,
            "user_initials": _initials(empresa["nombre"]),
            "user_name": empresa["nombre"], "user_role": _role_label(user["rol"]),
            "nominas": nom, "rol": user["rol"],
        },
    )


@router.get("/calendario", response_class=HTMLResponse)
async def calendario(request: Request):
    user, empresa = await _get_tenant_or_401(request)
    eventos = await database.list_eventos(empresa["id"])
    return await request.app.state.render_template(
        "client_calendario.html",
        {
            "request": request, "user": user, "empresa": empresa,
            "user_initials": _initials(empresa["nombre"]),
            "user_name": empresa["nombre"], "user_role": _role_label(user["rol"]),
            "eventos": eventos, "rol": user["rol"],
        },
    )


@router.get("/mensajes", response_class=HTMLResponse)
async def mensajes(request: Request):
    user, empresa = await _get_tenant_or_401(request)
    notifs = await database.list_notificaciones(empresa["id"])
    return await request.app.state.render_template(
        "client_mensajes.html",
        {
            "request": request, "user": user, "empresa": empresa,
            "user_initials": _initials(empresa["nombre"]),
            "user_name": empresa["nombre"], "user_role": _role_label(user["rol"]),
            "notificaciones": notifs, "rol": user["rol"],
        },
    )



@router.get("/chat", response_class=HTMLResponse)
async def chat_page(request: Request):
    """Chat con GESTIA IA para el cliente."""
    user, empresa = await _get_tenant_or_401(request)
    return await request.app.state.render_template(
        "client_chat.html",
        {
            "request": request,
            "user": user,
            "empresa": empresa,
            "user_initials": _initials(empresa["nombre"]),
            "user_name": empresa["nombre"],
            "user_role": _role_label(user["rol"]),
            "rol": user["rol"],
        },
    )


@router.post("/chat", response_class=HTMLResponse)
async def chat_ask(request: Request):
    """Handle a chat message from client and return HTML partial for HTMX."""
    user, empresa = await _get_tenant_or_401(request)
    form = await request.form()
    query_val = (form.get("query") or "")
    query = str(query_val).strip()
    tenant_id = empresa["id"]

    if not query:
        return HTMLResponse(
            "<p class='text-text-tertiary text-sm'>Escribe una consulta para GESTIA.</p>"
        )

    result = await consultar_gestia(query, tenant_id=tenant_id, user_id=user["id"])

    response_text = result["response"]
    success = result["success"]

    return await request.app.state.render_template(
        "partials/_chat_answer.html",
        {
            "request": request,
            "query": query,
            "answer": response_text,
            "success": success,
            "agent": result["agent"],
            "routing_confidence": result.get("routing_confidence"),
            "strategy": result.get("strategy"),
            "specialists": result.get("specialists_consulted", []),
            "budget": result.get("budget"),
        },
    )


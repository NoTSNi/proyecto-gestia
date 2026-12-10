# PLAN DE MEJORAS — GESTIA (portal web · fases próximas)

> Documento vivo. Define QUÉ construir por qué, comparado con el mercado, en un
> orden claro. Regla: **se hace una fase entera antes de abrir la siguiente** — no se
> parchea. Todo verificable (demo por fase).

Fecha: 2026-12-07 · Autor: análisis de mercado GESTIA

---

## 1. Benchmark — qué hace el mercado y por qué funciona

Referencias reales estudiadas: **Holded, Quipu, Billin, Anfix, Declarando, Sage, A3/Wolters Kluwer, Contasimple, CopilotGestoria** (2025-2026).

| Funcionalidad | Holded | Quipu | Billin | Anfix | Declarando | **GESTIA hoy** |
|---|---|---|---|---|---|---|
| Portal/algo para clientes | ✅ | ✅ | 🔸 | ✅ | ✅ | ✅ básico |
| OCR de facturas (IA) | ✅ | ✅ | 🔸 | ✅ | ✅ | ⚠️ extrae texto, sin IA |
| IA asistente conversacional | 🔸 | ✅ Genius AI | ❌ | ❌ | 🔸 | ✅ chat, sin LLM real |
| Conciliación bancaria con IA | ✅ | 🔸 | ❌ | ❌ | 🔸 | ❌ |
| Categorización automática | ✅ | ✅ | ❌ | ✅ | ✅ | ❌ |
| Detección de anomalías | ✅ | 🔸 | ❌ | ❌ | ❌ | ❌ |
| Presentación automática AEAT | ❌ | genera, no presenta | ❌ | 🔸 | ✅ | ❌ |
| Avisos/plazos auto al cliente | 🔸 | 🔸 | 🔸 | 🔸 | ✅ | ✅ email |
| VeriFactu (SII de facturas) | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |

**Qué explica su éxito (lo que EL CLIENTE valora):**
1. **El cliente ve su información y actúa** — sube facturas, ve su estado, recibe avisos.
   *Le cuesta mantenerlos en la web: la fricción y la opacidad los ahuyentan.*
2. **IA que QUITA trabajo** — lectura de facturas, categorización, impuestos autocalculados.
   No es un "chat de juguete": es ahorro de horas.
3. **Avisos proactivos por email/notif** (vencimientos, docs pendientes).
4. **La asesoría revisa, el cliente aporta** — "trabajo colaborativo" en los mismos datos.
5. **VeriFactu es obligatorio** (plazo real: sociedades 01/01/2027, resto 01/07/2027) —
   es un argumento de venta, no una opción.

---

## 2. Qué NO hacer (para no patchear ni despilfarrar)

- ❌ **No construir una app móvil nativa** ahora (años de coste). Basta un web responsive y **PWA** (instalable, offline básico) — coste ~0.
- ❌ **No implementar VeriFactu ya** (obligatorio en 2027). Anotar como "cuando toque"; el diseño de facturas debe ser compatible.
- ❌ **No meter un ERP completo** (inventario/CRM) — fuera de foco.
- ❌ **No migrar la BD a Postgres** todavía — SQLite es suficiente para la demo y primeras fases; Postgres es del despliegue final.
- ❌ **No conectar un LLM de pago por token sin control** — el coste debe ser mínimo y acotado (ver §4).

---

## 3. Mejoras y funcionalidades, ordenadas por fases (entregables cerrados)

### Fase 1 — El cliente se siente DENTRO (impacto inmediato, coste ~0)
- [x] **Ver y descargar sus documentos**: rutas `/client/documentos/{id}/ver|descargar` con aislamiento por tenant + botones en la plantilla.
- [x] **Estados claros**: resumen "Pendientes / Validadas / Registradas" en la página de facturas del cliente.
- [x] **Mis datos de contacto editables** por el cliente: página `/client/miperfil` (email, teléfono, móvil, WhatsApp, web, dirección, municipio, provincia).
- [x] **Notificaciones visuales en el portal** al subir documento y al registrar/validar factura (en "Mensajes").
- [x] **Email real de confirmación** al subir documento (a `email_contacto` del cliente).
- [ ] Subir facturas desde el móvil con cámara (input de cámara, pulir responsive).
- [ ] Migrar avisos de plazos pendientes a notificaciones visuales del cliente (además del email del cron).

### Fase 2 — La IA trabaja (coste mínimo, ver §4)
- [x] **LLM conectado al chat de GESTIA**: `agents/llm_client.py` (Gemini por defecto con `GEMINI_API_KEY`, modelo `gemini-3.5-flash-lite`; OpenRouter alternativo con `GESTIA_LLM_PROVIDER=openrouter`). El especialista redacta su respuesta final con el LLM + KB curada (`_refinar_con_llm`), con fallback seguro a reglas si no hay clave o falla. Verificado E2E: chat contable → `redactado_con_llm: True`.
- [x] **OCR con IA de facturas**: botón "🤖 Extraer con IA" en el portal cliente — sube PDF/imagen, Gemini (`gemini-3.5-flash-lite`, multimodal) extrae emisor/NIF/fecha/nº/concepto/base/IVA/total y los pre-rellena para que el cliente valide. Seguro: la sugerencia nunca se registra sin validación (el agente propone, el cliente decide). Vía `web/services/extraccion.py` (imagen→visión, PDF→texto) + `/client/facturas/extraer`.
- [x] **Categorización automática de gastos**: el LLM propone la categoría (transporte, hostelería, oficina, tecnología, suministros, marketing, formación, seguros, profesionales, otros) en la extracción OCR y se pre-rellena en el formulario con select; el cliente valida/corrige. El campo `categoria` se guarda en BD (DEFAULT 'otros') y es editable en la tabla de pendientes.
- [ ] Asistente que calcula el modelo (303/130/111) a partir de los datos del tenant y lo presenta a la asesoría para revisión.

### Fase 3 — El portal conversacional (lo que te separa del resto)
10. **Chat contextual** en el portal del cliente que recuerda SU información (no genérico): "¿me quedan pagos pendientes? ¿cuánto he facturado este trimestre?"
11. **Detección proactiva de oportunidades** (ya hecho en asesoría: alertas de beneficios) extendida a los clientes.
12. **Bandeja de tareas para el asesor** (colas: facturas sin clasificar, docs sin validar, plazos hoy) — productividad interna.

### Fase 4 — Entrega y confianza
13. **PWA** (instalable, icono) + dominio propio + HTTPS estable (deploy permanente).
14. **Panel de administración multi-empresa** ya completo (está) + exportación de informes.
15. **Notificaciones por email reales** consolidadas (SMTP ya configurado).

> VeriFactu queda anotado para cuando toque (2027) — no bloquear.

---

## 4. IA con COSTE MÍNIMO — estrategia

| Capa | Cómo | Coste |
|---|---|---|
| **LLM del chat** | DeepSeek / Gemini free / OpenRouter modelos gratuitos configurados con `model routing` (ya existe en `agents/model_routing.py`) | ~0 € (tier gratuito) |
| **OCR facturas** | librería local (PaddleOCR/tesseract) o Gemini vision en free tier para extracción | ~0 € |
| **Categorización** | reglas + LLM barato (gasto acotado por consulta con AgentBudget, ya existe) | centavos |
| **Cálculo de modelos** | determinista (código) con datos del tenant | 0 € |
| **Límites** | `AgentBudget` (ya implementado) fija token/consulta — sin fugas | controlado |

Regla irrompible: **el LLM solo PRODUCE sugerencias/redacciones; los cálculos y la lógica fiscal son deterministas**. Así el error no cuesta dinero y el coste es mínimo.

---

## 5. Orden de ejecución recomendado (cada fase se verifica Y se demuestra)

1. **Fase 1 (ver/descargar docs + estados + notificaciones + datos editables)** — demo enseñable YA. [1-2 sesiones]
2. **Fase 2.6 (conectar LLM al chat)** — la IA habla en serio. [1 sesión]
3. **Fase 3 (chat contextual + bandeja asesor)** — diferenciador. [2 sesiones]
4. **Fase 2.7/2.8 (OCR + categorización)** — ahorro real de horas. [2 sesiones]
5. **Fase 4 (PWA + deploy estable + dominio)** — comercializable. [1-2 sesiones]
6. (Cuando toque) **VeriFactu** en 2027.

---

## 6. Criterio de "terminado" por fase
- La función obra en navegador real (TestClient + vista manual en el túnel).
- 49+ tests siguen pasando.
- Registrado en ROADMAP con su estado.
- Demo enseñable: entro como cliente y veo el valor sin explicación.

---

## 8. Principios arquitectónicos transversales (pedidos del cliente)

Estos dos principios aplican a TODAS las fases; no son fases aparte.

### 8.1 n8n para tareas repetitivas y flujos que ahorran tokens
- **Qué mover a n8n:** lo mecánico y repetitivo que NO requiere el LLM de GESTIA:
  recordatorios de plazos, avisos de documentos/facturas, consolidación, envíos
  multi-canal, conciliación, notificaciones de estado.
- **Cómo se conecta:** GESTIA ya publica eventos por webhook
  (`CommsPortal.notificar_n8n` → `GESTIA_N8N_WEBHOOK_URL`): `documento_recibido`,
  `factura_registrada`, `cliente_nuevo`, más los del cron. n8n recibe el evento,
  aplica el flujo (email/notif/actualización) y ahorra los tokens que gastaría un
  agente en cada repetición.
- **Regla:** el LLM solo interviene donde hace falta razonamiento; lo repetitivo
  es **código determinista o flujo n8n**, nunca tokens.
- **Estado de despliegue:** no hay instancia n8n aún; se levanta con el deploy
  (Docker) y se conecta al hook.

### 8.2 Todo lo gestiona/administra un BOT de Hermes Agent
- **Un perfil de Hermes "gestia-admin"** orquesta el portal en cada contexto de
  cliente: inicia/stopea servicios, lanza el cron, revisa salud, aplica
  actualizaciones, resume errores (patrón `fleet-manager` del repo gestia-bot-fleet).
- **El web sigue siendo la interfaz** (asesor/cliente), pero la *operación* del
  sistema la administra el bot (no se necesitan comandos manuales).
- **En la web**, el bot se refleja como el "operador" que: redacta avisos,
  marca estados, detecta incidencias y propone acciones; la asesoría confirma.
- **Encaje con n8n:** el bot Hermes decide/razona; n8n ejecuta lo mecánico; GESTIA
  aporta los datos. Tres capas que no se duplican.

> Ambos principios quedan anotados para aplicarse en cada fase; no bloquean la
> Fase 1 (UX del cliente) porque precisan del deploy (n8n/Docker) que llega en Fase 4.

---

## 7. Qué necesitamos decidir antes de Fase 4 (deploy)
- **¿Dónde ponemos la demo permanente?** Railway free (0 €, sin tarjeta) vs VPS (~5€/mes). Recomendado: **Railway free** para demo y VPS cuando haya clientes de pago.
- **Dominio** propio (opcional ~10€/año) para dar imagen.
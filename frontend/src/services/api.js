import {
  MOCK_CASES,
  INITIAL_DOCUMENTS,
  EDITORIAL_INSPIRATIONS,
} from '../data/mockCases'

const API_BASE_URL = 'http://localhost:5000/api'

const formatNowTime = () =>
  new Date().toLocaleTimeString('es-CO', {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  })

const formatShortTime = () =>
  new Date().toLocaleTimeString('es-CO', {
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  })

const delay = (ms = 450) => new Promise((resolve) => setTimeout(resolve, ms))

/**
 * OPERACIÓN REAL: Consulta en vivo a GET http://localhost:5000/api/health
 */
export async function checkBackendHealth() {
  const response = await fetch(`${API_BASE_URL}/health`)
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`)
  }
  return response.json()
}

const STATUS_LABELS = {
  valido: 'Válido',
  insuficiente: 'Faltan datos',
  contradictorio: 'Contradictorio',
  ajeno: 'Tema ajeno',
}

function mapBackendStop(stop, idx) {
  return {
    order: stop.order || idx + 1,
    name: stop.name || stop.place || `Parada ${idx + 1}`,
    category: stop.category || '',
    timeSlot: stop.timeSlot || stop.duration || 'Tiempo sugerido',
    lat: stop.lat,
    lng: stop.lng,
    distanceFromPrev:
      stop.distanceFromPrev || stop.distance_note || 'No verificado',
    transportMode: stop.transportMode || '',
    estimatedCost: stop.estimatedCost || 'Según consumo',
    image: stop.image || null,
    description: stop.description || stop.activity || '',
    sources: Array.isArray(stop.sources) ? stop.sources : [],
  }
}

function mapBackendItinerary(itin) {
  if (!itin) return null
  const stops = Array.isArray(itin.stops)
    ? itin.stops.map(mapBackendStop)
    : []
  const sources = Array.isArray(itin.sources_used)
    ? itin.sources_used
    : Array.isArray(itin.sources)
    ? itin.sources
    : []

  return {
    id: itin.itinerary_id || itin.id,
    title: itin.title,
    editorialSubtitle: itin.summary || '',
    totalDistance:
      stops.find((s) => s.distanceFromPrev && s.distanceFromPrev !== 'No verificado')
        ? 'Según ruta consultada'
        : 'Ver detalle por parada',
    totalDuration: `${stops.length} paradas`,
    estimatedBudget: itin.estimated_budget || 'Por definir',
    budgetBreakdown: [],
    confirmed: Boolean(itin.confirmed),
    confirmedAt: itin.confirmed_at || null,
    confirmationCode: itin.confirmed
      ? `SQLITE-${itin.itinerary_id || itin.id}`
      : null,
    stops,
    citedSources: sources,
    warnings: Array.isArray(itin.warnings) ? itin.warnings : [],
  }
}

function mapBackendCase(row) {
  const analysis = row.analysis || {}
  const extracted = analysis.extracted_data || {}
  const zone =
    extracted.destination_or_zone ||
    extracted.user_location ||
    row.location ||
    null

  const rawLogs = Array.isArray(row.execution_logs) ? row.execution_logs : []
  const rawMessages = Array.isArray(row.messages) ? row.messages : []
  const latestItinerary =
    Array.isArray(row.itineraries) && row.itineraries.length > 0
      ? row.itineraries[0]
      : row.latest_itinerary || null

  const assistantIntro =
    analysis.validation_status === 'valido'
      ? `Tu solicitud quedó validada${zone ? ` para ${zone}` : ''}. ${analysis.reason || ''}`.trim()
      : `${analysis.reason || ''} ${(analysis.clarification_questions || [])[0] || ''}`.trim()

  const chatHistory =
    rawMessages.length > 0
      ? rawMessages.map((m) => ({
          id: `msg-db-${m.id}`,
          role: m.role,
          content: m.content,
          timestamp: m.created_at || '',
        }))
      : assistantIntro
      ? [
          {
            id: `msg-intro-${row.id}`,
            role: 'assistant',
            content: assistantIntro,
            timestamp: row.created_at || '',
          },
        ]
      : []

  return {
    id: String(row.id),
    dbId: Number(row.id),
    isDemo: false,
    title: zone ? `Caso #${row.id} · ${zone}` : `Caso #${row.id}`,
    shortLabel: `#${row.id} · ${STATUS_LABELS[row.validation_status] || row.validation_status}${
      zone ? ` (${zone})` : ''
    }`,
    createdAt: row.created_at || 'Persistido en SQLite',
    coverImage: null,
    regionTag: zone || 'Zona no identificada',
    formSnapshot: {
      description: row.description || '',
      currentLocation: row.location || '',
      budget: row.budget || '',
      availableTime: row.available_time || '',
      interests: row.interests || '',
      imagePreview: null,
      imageName: row.image_path || '',
    },
    validationStatus: row.validation_status,
    validationSummary: analysis.reason || '',
    clarificationQuestions: analysis.clarification_questions || [],
    extractedData: extracted,
    imageSaved: row.image_path || null,
    structuredJson: {
      case_id: row.id,
      status: row.status,
      image_saved: row.image_path || null,
      analysis,
    },
    itinerary: mapBackendItinerary(latestItinerary),
    chatHistory,
    traceabilityLogs: rawLogs.map((log) => ({
      id: `tr-db-${log.id}`,
      agent: log.agent_name,
      tool: log.tool_name,
      source: log.source_used || 'SQLite',
      status: log.status,
      timestamp: log.created_at || '',
      detail: log.details ? JSON.stringify(log.details) : '',
    })),
  }
}

/**
 * OPERACIÓN REAL: Consulta GET /api/cases en Flask (SQLite) y mantiene los
 * escenarios de demostración disponibles para evaluación académica.
 */
export async function getCases() {
  try {
    const response = await fetch(`${API_BASE_URL}/cases`)
    if (response.ok) {
      const body = await response.json()
      if (body?.status === 'ok' && Array.isArray(body.cases)) {
        const persisted = body.cases.map(mapBackendCase)
        return [...persisted, ...structuredClone(MOCK_CASES)]
      }
    }
  } catch {
    // Si Flask no está disponible, se devuelven los demos locales
  }
  return structuredClone(MOCK_CASES)
}

/**
 * OPERACIÓN REAL: Consulta el detalle completo de un caso persistido (GET /api/cases/:id).
 */
export async function getCaseById(caseId) {
  const response = await fetch(`${API_BASE_URL}/cases/${caseId}`)
  let body = null
  try {
    body = await response.json()
  } catch {
    body = null
  }
  if (!response.ok || body?.status !== 'ok' || !body?.case) {
    throw new Error(
      body?.error || `No se pudo obtener el caso #${caseId} (HTTP ${response.status}).`
    )
  }
  return mapBackendCase(body.case)
}

export function getInitialDocuments() {
  return structuredClone(INITIAL_DOCUMENTS)
}

export function getEditorialInspirations() {
  return structuredClone(EDITORIAL_INSPIRATIONS)
}

function mapBackendDocument(doc) {
  const originLabel =
    doc.origin === 'precargado' ? 'Precargado (data/)' : 'Subido por usuario'
  const chunks = Number(doc.chunk_count || 0)
  return {
    id: `rag-${doc.origin || 'doc'}-${doc.filename}`,
    name: doc.filename,
    type: String(doc.file_type || 'DOC').toUpperCase(),
    chunkCount: chunks,
    origin: doc.origin || 'usuario',
    status: `${chunks} fragmentos · ${originLabel}`,
    isDemo: false,
  }
}

/**
 * OPERACIÓN REAL: Obtiene los documentos indexados en RAG desde Flask (GET /api/documents).
 */
export async function getDocuments() {
  const response = await fetch(`${API_BASE_URL}/documents`)
  let body = null
  try {
    body = await response.json()
  } catch {
    body = null
  }
  if (!response.ok || body?.status !== 'ok') {
    throw new Error(
      body?.error || `No se pudo obtener la lista de documentos (HTTP ${response.status}).`
    )
  }
  return (body.documents || []).map(mapBackendDocument)
}

/**
 * OPERACIÓN REAL: Sube un documento (.pdf, .txt, .csv) e indexa sus fragmentos
 * en el motor RAG del backend Flask (POST /api/documents).
 */
export async function uploadDocument(file) {
  const formData = new FormData()
  formData.append('file', file)

  let response
  try {
    response = await fetch(`${API_BASE_URL}/documents`, {
      method: 'POST',
      body: formData,
    })
  } catch {
    throw new Error(
      'No se pudo conectar con Flask en el puerto 5000 para subir el documento.'
    )
  }

  let body = null
  try {
    body = await response.json()
  } catch {
    body = null
  }

  if (!response.ok || body?.status !== 'ok' || !body?.document) {
    throw new Error(
      body?.error || `Error al indexar "${file.name}" (HTTP ${response.status}).`
    )
  }

  return mapBackendDocument(body.document)
}

/**
 * OPERACIÓN REAL: Agente 1 (Validador Multimodal con Gemini) vía
 * POST http://localhost:5000/api/cases/analyze (multipart/form-data).
 *
 * Devuelve un "caso" con la misma forma que usan las vistas (Mi viaje,
 * Asistente y Panel técnico). En esta etapa el backend solo valida; el
 * itinerario lo generará el Agente Planificador en una etapa posterior,
 * por eso `itinerary` es null.
 *
 * Lanza un Error con mensaje legible si Flask no responde o devuelve error.
 */
export async function analyzeCase(payload) {
  const formData = new FormData()
  formData.append('description', (payload.description || '').trim())

  const optionalFields = {
    location: payload.currentLocation,
    budget: payload.budget,
    available_time: payload.availableTime,
    interests: payload.interests,
  }
  Object.entries(optionalFields).forEach(([key, value]) => {
    const text = (value || '').trim()
    if (text) formData.append(key, text)
  })

  if (payload.imagePreview) {
    const imageBlob = await (await fetch(payload.imagePreview)).blob()
    formData.append('image', imageBlob, payload.imageName || 'referencia.jpg')
  }

  let response
  try {
    response = await fetch(`${API_BASE_URL}/cases/analyze`, {
      method: 'POST',
      body: formData,
    })
  } catch {
    throw new Error(
      'No pudimos conectarnos con el servidor. Verifica que el backend Flask esté encendido en el puerto 5000.'
    )
  }

  let body = null
  try {
    body = await response.json()
  } catch {
    body = null
  }

  if (!response.ok || body?.status !== 'ok') {
    throw new Error(
      body?.error ||
        `El servidor respondió con un error (HTTP ${response.status}). Intenta de nuevo.`
    )
  }

  const analysis = body.analysis
  const extracted = analysis.extracted_data || {}
  const nowFull = formatNowTime()
  const nowShort = formatShortTime()
  const caseId = body.case_id ? String(body.case_id) : `case-${Date.now().toString().slice(-6)}`
  const zone =
    extracted.destination_or_zone ||
    extracted.user_location ||
    (payload.currentLocation || '').trim() ||
    null

  const assistantIntro =
    analysis.validation_status === 'valido'
      ? `Tu solicitud quedó validada${zone ? ` para ${zone}` : ''}. ${analysis.reason}`
      : `${analysis.reason} ${
          analysis.clarification_questions[0] || ''
        }`.trim()

  return {
    id: caseId,
    dbId: body.case_id || null,
    isDemo: false,
    title: zone ? `Caso #${caseId} · ${zone}` : `Caso #${caseId}`,
    shortLabel: `#${caseId} · ${STATUS_LABELS[analysis.validation_status]}${
      zone ? ` (${zone})` : ''
    }`,
    createdAt: `Análisis real · ${nowShort}`,
    coverImage: payload.imagePreview || null,
    regionTag: zone || 'Zona no identificada',
    formSnapshot: { ...payload },
    validationStatus: analysis.validation_status,
    validationSummary: analysis.reason,
    clarificationQuestions: analysis.clarification_questions,
    extractedData: extracted,
    imageSaved: body.image_saved,
    structuredJson: {
      case_id: body.case_id,
      case_status: body.case_status,
      image_saved: body.image_saved,
      analysis,
      itinerary: body.itinerary || null,
    },
    itinerary: mapBackendItinerary(body.itinerary),
    chatHistory: [
      {
        id: `msg-${Date.now()}`,
        role: 'assistant',
        content: assistantIntro,
        timestamp: nowShort,
      },
    ],
    traceabilityLogs: (body.trace || []).map((entry, idx) => ({
      id: `tr-real-${Date.now()}-${idx}`,
      agent: entry.agent,
      tool: entry.tool,
      source: entry.source,
      status: entry.status,
      timestamp: nowFull,
      detail: `Estado "${analysis.validation_status}"${
        body.image_saved ? ` · imagen ${body.image_saved}` : ''
      }.`,
    })),
  }
}

/**
 * OPERACIÓN REAL para casos persistidos en SQLite (POST /api/cases/:id/confirm-save).
 * Mantiene simulación únicamente para escenarios demo locales.
 */
export async function confirmSaveItinerary(caseId, payload = {}) {
  const isDemo = String(caseId).startsWith('case-demo-')
  if (isDemo) {
    await delay(380)
    const confirmedAt = formatNowTime()
    const confirmationCode = `VIAJE-${String(caseId)
      .slice(-4)
      .toUpperCase()}-${Math.floor(100 + Math.random() * 900)}`

    return {
      confirmed: true,
      confirmedAt,
      confirmationCode,
      traceLog: {
        id: `tr-confirm-${Date.now()}`,
        agent: 'Agente de Persistencia',
        tool: 'sqlite_save_verified_itinerary (simulación)',
        source: 'turismo.db -> tabla itineraries',
        status: 'verified',
        timestamp: confirmedAt,
        detail: `Confirmación explícita del usuario registrada (${confirmationCode}).`,
      },
    }
  }

  const response = await fetch(`${API_BASE_URL}/cases/${caseId}/confirm-save`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  const body = await response.json().catch(() => null)
  if (!response.ok || body?.status !== 'ok') {
    throw new Error(
      body?.error || `No se pudo confirmar el itinerario (HTTP ${response.status}).`
    )
  }

  return {
    confirmed: true,
    confirmedAt: body.confirmed_at,
    confirmationCode: `SQLITE-${body.itinerary_id}`,
    traceLog: {
      id: `tr-confirm-${body.log_id || Date.now()}`,
      agent: 'Agente de Persistencia',
      tool: 'storage_tool.confirm_and_save_itinerary',
      source: 'SQLite (itineraries)',
      status: 'verified',
      timestamp: body.confirmed_at || formatNowTime(),
      detail: `Confirmación persistida en SQLite (itinerary_id=${body.itinerary_id}).`,
    },
  }
}

/**
 * OPERACIÓN REAL: Envía mensaje al chat contextual del caso en SQLite
 * (POST /api/cases/:id/chat). Mantiene simulación únicamente para casos demo.
 */
export async function sendChatMessage(caseId, message, activeCaseContext = null) {
  const isDemo = String(caseId).startsWith('case-demo-')
  if (!isDemo) {
    const response = await fetch(`${API_BASE_URL}/cases/${caseId}/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message }),
    })
    const body = await response.json().catch(() => null)
    if (!response.ok || body?.status !== 'ok') {
      throw new Error(
        body?.error || `No se pudo enviar el mensaje (HTTP ${response.status}).`
      )
    }

    const nowShort = formatShortTime()
    const nowFull = formatNowTime()
    const mappedMessages = Array.isArray(body.messages)
      ? body.messages.map((m) => ({
          id: `msg-db-${m.id}`,
          role: m.role,
          content: m.content,
          timestamp: m.created_at || nowShort,
        }))
      : null

    const traceLogs = (body.trace || []).map((entry, idx) => ({
      id: `tr-chat-${Date.now()}-${idx}`,
      agent: entry.agent,
      tool: entry.tool,
      source: entry.source,
      status: entry.status,
      timestamp: nowFull,
      detail:
        body.sources_used?.length > 0
          ? `Fuentes: ${body.sources_used.join(', ')}`
          : 'Respuesta basada en historial del caso.',
    }))

    return {
      assistantMessage: {
        id: `msg-ast-${Date.now()}`,
        role: 'assistant',
        content: body.reply,
        timestamp: nowShort,
      },
      messages: mappedMessages,
      sourcesUsed: body.sources_used || [],
      traceLogs,
      traceLog: traceLogs[traceLogs.length - 1] || null,
    }
  }

  await delay(420)
  const nowShort = formatShortTime()
  const nowFull = formatNowTime()
  const lower = message.toLowerCase()

  let reply =
    'Tomé nota de tu mensaje para ajustar el viaje. En cuanto conectemos el backend final, podré recalcular automáticamente las paradas en base a esta indicación.'

  if (lower.includes('lluv') || lower.includes('clima')) {
    reply =
      'Si llueve, te recomiendo mantener las paradas bajo techo (Museo del Oro, Museo Botero y la cafetería en casona colonial) y cambiar la subida al mirador abierto por el Centro Cultural Gabriel García Márquez.'
  } else if (
    lower.includes('presupuesto') ||
    lower.includes('barat') ||
    lower.includes('costo') ||
    lower.includes('económ') ||
    lower.includes('econom')
  ) {
    reply =
      'Para gastar menos puedes aprovechar el ingreso gratuito al Museo Botero y cenar en el centro histórico antes de subir al mirador, ahorrando alrededor de $55.000 COP por persona.'
  } else if (
    lower.includes('transporte') ||
    lower.includes('llegar') ||
    lower.includes('distancia') ||
    lower.includes('caminar')
  ) {
    reply =
      'Las paradas del centro están muy cerca entre sí (menos de 10 minutos caminando). Solo te recomiendo tomar taxi o transporte público para el tramo hacia la base del mirador.'
  } else if (
    activeCaseContext?.validationStatus &&
    activeCaseContext.validationStatus !== 'valido'
  ) {
    reply =
      'Todavía nos faltan algunos datos básicos o resolver el ajuste indicado en "Mi viaje". Pulsa en "Modificar datos" para actualizar tu punto de inicio, tiempo o presupuesto.'
  }

  return {
    assistantMessage: {
      id: `msg-ast-${Date.now()}`,
      role: 'assistant',
      content: reply,
      timestamp: nowShort,
    },
    traceLog: {
      id: `tr-chat-${Date.now()}`,
      agent: 'Agente Conversacional',
      tool: 'contextual_case_chat (simulación)',
      source: `Caso activo ${caseId}`,
      status: 'ok',
      timestamp: nowFull,
      detail: `Respuesta generada para consulta del viajero: "${message.slice(
        0,
        42
      )}".`,
    },
  }
}

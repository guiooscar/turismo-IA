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

/**
 * DEMO / SIMULACIÓN: Devuelve los 4 escenarios iniciales de demostración.
 */
export async function getCases() {
  await delay(140)
  return structuredClone(MOCK_CASES)
}

export function getInitialDocuments() {
  return structuredClone(INITIAL_DOCUMENTS)
}

export function getEditorialInspirations() {
  return structuredClone(EDITORIAL_INSPIRATIONS)
}

/**
 * DEMO / STUB listo para conectar con POST /api/documents/upload en Flask.
 */
export async function uploadDocument(file) {
  await delay(360)
  const extension = file.name.split('.').pop()?.toUpperCase() || 'DOC'
  const sizeKb = Math.max(1, Math.round(file.size / 1024))
  const sizeLabel =
    sizeKb >= 1024 ? `${(sizeKb / 1024).toFixed(1)} MB` : `${sizeKb} KB`

  return {
    id: `doc-${Date.now()}`,
    name: file.name,
    type: extension,
    sizeLabel,
    status: 'Cargado en sesión (Simulación)',
    isDemo: false,
    uploadedAt: formatNowTime(),
  }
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
  const caseId = `case-${Date.now().toString().slice(-6)}`
  const zone =
    extracted.destination_or_zone ||
    extracted.user_location ||
    (payload.currentLocation || '').trim() ||
    null

  const STATUS_LABELS = {
    valido: 'Válido',
    insuficiente: 'Faltan datos',
    contradictorio: 'Contradictorio',
    ajeno: 'Tema ajeno',
  }

  const assistantIntro =
    analysis.validation_status === 'valido'
      ? `Tu solicitud quedó validada${zone ? ` para ${zone}` : ''}. ${analysis.reason}`
      : `${analysis.reason} ${
          analysis.clarification_questions[0] || ''
        }`.trim()

  return {
    id: caseId,
    isDemo: false,
    title: zone ? `Solicitud para ${zone}` : `Solicitud #${caseId.slice(-4)}`,
    shortLabel: `Real · ${STATUS_LABELS[analysis.validation_status]}${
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
      image_saved: body.image_saved,
      analysis,
    },
    itinerary: null,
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
      detail: `Respuesta real del backend: estado "${analysis.validation_status}"${
        body.image_saved ? ` · imagen guardada como ${body.image_saved}` : ''
      }.`,
    })),
  }
}

/**
 * DEMO / STUB listo para conectar con POST /api/cases/:id/confirm en Flask.
 */
export async function confirmSaveItinerary(caseId) {
  await delay(380)
  const confirmedAt = formatNowTime()
  const confirmationCode = `VIAJE-${caseId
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

/**
 * DEMO / STUB listo para conectar con POST /api/cases/:id/chat en Flask.
 */
export async function sendChatMessage(caseId, message, activeCaseContext = null) {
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

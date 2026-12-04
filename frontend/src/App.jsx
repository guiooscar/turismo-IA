import { useCallback, useEffect, useState } from 'react'
import {
  ArrowRight,
  Compass,
  Map,
  MessageSquare,
  SlidersHorizontal,
} from 'lucide-react'
import './App.css'
import {
  analyzeCase,
  checkBackendHealth,
  confirmSaveItinerary,
  getCaseById,
  getCases,
  getDocuments,
  getEditorialInspirations,
  sendChatMessage,
  uploadDocument,
} from './services/api'
import CaseForm from './components/CaseForm'
import DocumentUploader from './components/DocumentUploader'
import AnalysisAndItinerary from './components/AnalysisAndItinerary'
import CaseChat from './components/CaseChat'
import TraceabilityPanel from './components/TraceabilityPanel'

const EMPTY_FORM = {
  description: '',
  currentLocation: '',
  budget: '',
  availableTime: '',
  interests: '',
  imagePreview: null,
  imageName: '',
}

function App() {
  // Conexión real con Flask (GET /api/health)
  const [backendStatus, setBackendStatus] = useState('loading')
  const [backendService, setBackendService] = useState('')

  // Cuatro espacios: 'explore' | 'trip' | 'assistant' | 'tech'
  const [activeSpace, setActiveSpace] = useState('explore')

  // Estado de la aplicación
  const [cases, setCases] = useState([])
  const [activeCaseId, setActiveCaseId] = useState('')
  const [formValues, setFormValues] = useState(EMPTY_FORM)
  const [documents, setDocuments] = useState([])
  const [documentsError, setDocumentsError] = useState('')
  const [inspirations] = useState(() => getEditorialInspirations())
  const [variantCounter, setVariantCounter] = useState(0)

  // Estados de carga
  const [isAnalyzing, setIsAnalyzing] = useState(false)
  const [isRegenerating, setIsRegenerating] = useState(false)
  const [isConfirming, setIsConfirming] = useState(false)
  const [isSendingChat, setIsSendingChat] = useState(false)
  const [analyzeError, setAnalyzeError] = useState('')

  const verifyFlaskConnection = useCallback(async () => {
    setBackendStatus('loading')
    try {
      const data = await checkBackendHealth()
      if (data?.status === 'ok') {
        setBackendStatus('connected')
        setBackendService(data.service || 'turismo-ia-backend')
      } else {
        setBackendStatus('error')
      }
    } catch {
      setBackendStatus('error')
    }
  }, [])

  const loadDemoWorkspace = useCallback(async () => {
    const [initialCases, initialDocs] = await Promise.all([
      getCases(),
      getDocuments().catch(() => []),
    ])
    setCases(initialCases)
    if (initialCases.length > 0) {
      const first = initialCases[0]
      setActiveCaseId(first.id)
      setFormValues({ ...EMPTY_FORM, ...first.formSnapshot })
    }
    setDocuments(initialDocs)
    setVariantCounter(0)
  }, [])

  useEffect(() => {
    let active = true

    checkBackendHealth()
      .then((data) => {
        if (!active) return
        if (data?.status === 'ok') {
          setBackendStatus('connected')
          setBackendService(data.service || 'turismo-ia-backend')
        } else {
          setBackendStatus('error')
        }
      })
      .catch(() => {
        if (active) setBackendStatus('error')
      })

    getCases().then((initialCases) => {
      if (!active) return
      setCases(initialCases)
      if (initialCases.length > 0) {
        const first = initialCases[0]
        setActiveCaseId(first.id)
        setFormValues({ ...EMPTY_FORM, ...first.formSnapshot })
      }
    })

    getDocuments()
      .then((docs) => {
        if (!active) return
        setDocuments(docs)
        setDocumentsError('')
      })
      .catch(() => {
        if (!active) return
        setDocumentsError(
          'No se pudo cargar la lista real de documentos desde Flask (puerto 5000).'
        )
      })

    return () => {
      active = false
    }
  }, [])

  const activeCase = cases.find((item) => item.id === activeCaseId) || null

  const navigateToSpace = (spaceId) => {
    setActiveSpace(spaceId)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  const handleSelectCase = async (caseId) => {
    setActiveCaseId(caseId)
    const found = cases.find((c) => c.id === caseId)
    if (found?.formSnapshot) {
      setFormValues({ ...EMPTY_FORM, ...found.formSnapshot })
    }
    if (found && !found.isDemo) {
      try {
        const detailed = await getCaseById(caseId)
        setCases((prev) =>
          prev.map((item) => (item.id === caseId ? detailed : item))
        )
      } catch {
        // Conserva el resumen ya cargado si falla la actualización puntual
      }
    }
  }

  const handleUseInspiration = (preset) => {
    setFormValues((prev) => ({
      ...prev,
      ...preset,
    }))
    window.scrollTo({ top: 140, behavior: 'smooth' })
  }

  const handleChangeField = (field, value) => {
    setFormValues((prev) => ({ ...prev, [field]: value }))
  }

  const handleResetBlankForm = () => {
    setFormValues(EMPTY_FORM)
  }

  const handleAnalyzeSubmit = async () => {
    setAnalyzeError('')
    setIsAnalyzing(true)
    try {
      const createdCase = await analyzeCase(formValues, documents, 0)
      setCases((prev) => [createdCase, ...prev])
      setActiveCaseId(createdCase.id)
      setVariantCounter(0)
      navigateToSpace('trip')
    } catch (error) {
      setAnalyzeError(error.message || 'No se pudo analizar la solicitud.')
    } finally {
      setIsAnalyzing(false)
    }
  }

  const handleRegenerateItinerary = async () => {
    const sourceForm = activeCase?.formSnapshot || formValues
    const nextSeed = variantCounter + 1
    setAnalyzeError('')
    setIsRegenerating(true)
    try {
      const regeneratedCase = await analyzeCase(
        sourceForm,
        documents,
        nextSeed
      )
      setCases((prev) => [regeneratedCase, ...prev])
      setActiveCaseId(regeneratedCase.id)
      setVariantCounter(nextSeed)
    } catch (error) {
      setAnalyzeError(error.message || 'No se pudo regenerar la ruta.')
    } finally {
      setIsRegenerating(false)
    }
  }

  const handleUploadDocument = async (file) => {
    const uploaded = await uploadDocument(file)
    setDocumentsError('')
    setDocuments((prev) => [
      uploaded,
      ...prev.filter((d) => d.name !== uploaded.name),
    ])
  }

  const handleRemoveDocument = (docId) => {
    setDocuments((prev) => prev.filter((d) => d.id !== docId))
  }

  const handleConfirmItinerary = async () => {
    if (!activeCase?.itinerary || activeCase.itinerary.confirmed) return
    setIsConfirming(true)
    try {
      const result = await confirmSaveItinerary(activeCase.id, {
        itinerary_id: activeCase.itinerary.id,
        title: activeCase.itinerary.title,
        summary: activeCase.itinerary.editorialSubtitle,
        stops: activeCase.itinerary.stops,
        estimated_budget: activeCase.itinerary.estimatedBudget,
        sources: activeCase.itinerary.citedSources,
      })
      setCases((prev) =>
        prev.map((item) => {
          if (item.id !== activeCase.id) return item
          return {
            ...item,
            itinerary: {
              ...item.itinerary,
              confirmed: result.confirmed,
              confirmedAt: result.confirmedAt,
              confirmationCode: result.confirmationCode,
            },
            traceabilityLogs: [...item.traceabilityLogs, result.traceLog],
          }
        })
      )
    } finally {
      setIsConfirming(false)
    }
  }

  const handleSendChatMessage = async (text) => {
    if (!activeCase) return
    const nowShort = new Date().toLocaleTimeString('es-CO', {
      hour: '2-digit',
      minute: '2-digit',
      hour12: false,
    })

    const userMsg = {
      id: `msg-usr-${Date.now()}`,
      role: 'user',
      content: text,
      timestamp: nowShort,
    }

    setCases((prev) =>
      prev.map((item) =>
        item.id === activeCase.id
          ? { ...item, chatHistory: [...item.chatHistory, userMsg] }
          : item
      )
    )

    setIsSendingChat(true)
    try {
      const result = await sendChatMessage(
        activeCase.id,
        text,
        activeCase
      )
      const extraLogs = result.traceLogs || (result.traceLog ? [result.traceLog] : [])
      setCases((prev) =>
        prev.map((item) =>
          item.id === activeCase.id
            ? {
                ...item,
                chatHistory: result.messages || [
                  ...item.chatHistory,
                  result.assistantMessage,
                ],
                traceabilityLogs: [...item.traceabilityLogs, ...extraLogs],
              }
            : item
        )
      )
    } catch (error) {
      const errMsg = {
        id: `msg-err-${Date.now()}`,
        role: 'assistant',
        content: `No se pudo responder: ${error.message}`,
        timestamp: nowShort,
      }
      setCases((prev) =>
        prev.map((item) =>
          item.id === activeCase.id
            ? { ...item, chatHistory: [...item.chatHistory, errMsg] }
            : item
        )
      )
    } finally {
      setIsSendingChat(false)
    }
  }

  return (
    <div className="app-layout">
      {/* Barra superior limpia y evidente */}
      <header className="top-nav-header">
        <div className="top-nav-container">
          <div
            className="brand-home"
            role="button"
            tabIndex={0}
            onClick={() => navigateToSpace('explore')}
            onKeyDown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') navigateToSpace('explore')
            }}
          >
            <span className="brand-emblem" aria-hidden="true">
              TI
            </span>
            <span className="brand-name">Turismo IA</span>
          </div>

          <nav className="traveler-nav" aria-label="Navegación principal">
            <button
              type="button"
              className={`nav-tab ${activeSpace === 'explore' ? 'nav-tab--active' : ''
                }`}
              onClick={() => navigateToSpace('explore')}
              aria-current={activeSpace === 'explore' ? 'page' : undefined}
            >
              <Compass size={16} />
              <span>Explorar</span>
            </button>

            <button
              type="button"
              className={`nav-tab ${activeSpace === 'trip' ? 'nav-tab--active' : ''
                }`}
              onClick={() => navigateToSpace('trip')}
              aria-current={activeSpace === 'trip' ? 'page' : undefined}
            >
              <Map size={16} />
              <span>Mi viaje</span>
              {activeCase?.itinerary?.confirmed && (
                <span className="nav-verified-dot" title="Viaje confirmado" />
              )}
            </button>

            <button
              type="button"
              className={`nav-tab ${activeSpace === 'assistant' ? 'nav-tab--active' : ''
                }`}
              onClick={() => navigateToSpace('assistant')}
              aria-current={activeSpace === 'assistant' ? 'page' : undefined}
            >
              <MessageSquare size={16} />
              <span>Asistente</span>
            </button>
          </nav>

          {/* Acceso separado al Panel Técnico para evaluación académica */}
          <button
            type="button"
            className={`tech-nav-btn ${activeSpace === 'tech' ? 'tech-nav-btn--active' : ''
              }`}
            onClick={() => navigateToSpace('tech')}
            aria-current={activeSpace === 'tech' ? 'page' : undefined}
            title="Espacio independiente para demostración académica: agentes, RAG, Flask y trazabilidad"
          >
            <span
              className={`tech-live-dot tech-live-dot--${backendStatus}`}
              aria-hidden="true"
            />
            <SlidersHorizontal size={15} />
            <span>Panel técnico</span>
          </button>
        </div>
      </header>

      {/* Contenido principal según el espacio */}
      <main className="main-container">
        {/* 1. EXPLORAR */}
        {activeSpace === 'explore' && (
          <div className="explore-view">
            <section className="hero-simple">
              <h1 className="hero-title">Tu próximo viaje comienza aquí</h1>
              <p className="hero-description">
                Cuéntanos qué quieres conocer, cuánto tiempo tienes y tu presupuesto: creamos un recorrido a tu medida con mapa, horarios y costos claros.
              </p>

              {activeCase?.itinerary && (
                <button
                  type="button"
                  className="hero-example-link"
                  onClick={() => navigateToSpace('trip')}
                >
                  <span>Ver ejemplo de viaje listo: “{activeCase.itinerary.title}”</span>
                  <ArrowRight size={15} />
                </button>
              )}
            </section>

            <div className="explore-form-wrapper">
              <CaseForm
                formValues={formValues}
                onChangeField={handleChangeField}
                onSubmit={handleAnalyzeSubmit}
                onResetBlank={handleResetBlankForm}
                isAnalyzing={isAnalyzing}
                errorMessage={analyzeError}
                optionalDocsSlot={
                  <DocumentUploader
                    documents={documents}
                    onUploadFile={handleUploadDocument}
                    onRemoveDocument={handleRemoveDocument}
                    loadError={documentsError}
                    variant="simple"
                  />
                }
              />
            </div>

            <section
              className="inspiration-section"
              aria-labelledby="inspiration-heading"
            >
              <div className="inspiration-head">
                <h2 id="inspiration-heading" className="section-title">
                  ¿Buscas ideas para empezar?
                </h2>
                <p className="section-subtitle">
                  Elige cualquiera de estos destinos para cargar un ejemplo y adaptarlo a tu gusto.
                </p>
              </div>

              <div className="inspiration-grid">
                {inspirations.map((item) => (
                  <article key={item.id} className="inspiration-card">
                    <div className="inspiration-img-wrap">
                      <img
                        src={item.image}
                        alt={item.title}
                        loading="lazy"
                      />
                      <span className="inspiration-badge">{item.region}</span>
                    </div>
                    <div className="inspiration-body">
                      <h3>{item.title}</h3>
                      <p>{item.caption}</p>
                      <button
                        type="button"
                        className="btn-use-idea"
                        onClick={() => handleUseInspiration(item.preset)}
                      >
                        <span>Usar esta idea en el formulario</span>
                        <ArrowRight size={14} />
                      </button>
                    </div>
                  </article>
                ))}
              </div>
            </section>
          </div>
        )}

        {/* 2. MI VIAJE */}
        {activeSpace === 'trip' && (
          <AnalysisAndItinerary
            activeCase={activeCase}
            onConfirmItinerary={handleConfirmItinerary}
            onRegenerateItinerary={handleRegenerateItinerary}
            isConfirming={isConfirming}
            isRegenerating={isRegenerating}
            actionError={analyzeError}
            onNavigateSpace={navigateToSpace}
          />
        )}

        {/* 3. ASISTENTE */}
        {activeSpace === 'assistant' && (
          <CaseChat
            activeCase={activeCase}
            onSendMessage={handleSendChatMessage}
            isSending={isSendingChat}
            onNavigateSpace={navigateToSpace}
          />
        )}

        {/* 4. PANEL TÉCNICO */}
        {activeSpace === 'tech' && (
          <TraceabilityPanel
            logs={activeCase?.traceabilityLogs || []}
            activeCase={activeCase}
            cases={cases}
            activeCaseId={activeCaseId}
            onSelectCase={handleSelectCase}
            onResetDemos={loadDemoWorkspace}
            onNavigateSpace={navigateToSpace}
            documents={documents}
            onUploadFile={handleUploadDocument}
            onRemoveDocument={handleRemoveDocument}
            documentsError={documentsError}
            backendStatus={backendStatus}
            backendService={backendService}
            onRefreshHealth={verifyFlaskConnection}
          />
        )}
      </main>

      <footer className="simple-footer">
        <div className="simple-footer-inner">
          <span>Turismo IA · Planificación sencilla de experiencias de viaje</span>
          <span>
            {backendStatus === 'connected'
              ? `Conectado a servidor local (${backendService})`
              : 'Funcionando con datos de demostración locales'}
          </span>
        </div>
      </footer>
    </div>
  )
}

export default App

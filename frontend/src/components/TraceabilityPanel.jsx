import { useState } from 'react'
import {
  Activity,
  ArrowUpRight,
  Bot,
  Check,
  Code2,
  Copy,
  Cpu,
  Database,
  FileSearch,
  RefreshCw,
  RotateCcw,
  Route,
  Server,
  ShieldCheck,
  Terminal,
} from 'lucide-react'
import DocumentUploader from './DocumentUploader'

const TRACE_STATUS_STYLES = {
  ok: { label: 'OK', className: 'tech-status--ok' },
  verified: { label: 'CONFIRMADO', className: 'tech-status--verified' },
  pending_confirmation: {
    label: 'SIN CONFIRMAR',
    className: 'tech-status--pending',
  },
  warning: { label: 'ADVERTENCIA', className: 'tech-status--warning' },
  rejected: { label: 'RECHAZADO', className: 'tech-status--rejected' },
}

const PIPELINE_NODES = [
  { id: 'orch', name: 'Orquestador', role: 'Recepción y ruteo', Icon: Cpu },
  { id: 'val', name: 'Validador', role: 'Estado del caso', Icon: ShieldCheck },
  { id: 'rag', name: 'Motor RAG', role: 'Citas .pdf/.csv/.txt', Icon: FileSearch },
  { id: 'geo', name: 'Geoespacial', role: 'Nominatim + ORS', Icon: Route },
  { id: 'db', name: 'Persistencia', role: 'SQLite tras confirmar', Icon: Database },
]

function TraceabilityPanel({
  logs = [],
  activeCase = null,
  cases = [],
  activeCaseId = '',
  onSelectCase,
  onResetDemos,
  onNavigateSpace,
  documents = [],
  onUploadFile,
  onRemoveDocument,
  documentsError = '',
  backendStatus = 'loading',
  backendService = '',
  onRefreshHealth,
}) {
  const [copied, setCopied] = useState(false)

  const handleCopyJson = async () => {
    if (!activeCase?.structuredJson) return
    try {
      await navigator.clipboard.writeText(
        JSON.stringify(activeCase.structuredJson, null, 2)
      )
      setCopied(true)
      setTimeout(() => setCopied(false), 1800)
    } catch {
      setCopied(false)
    }
  }

  return (
    <div className="tech-panel-space">
      {/* 1. Cabecera del Panel Técnico + Distinción Real vs Demo */}
      <header className="tech-banner">
        <div className="tech-banner-copy">
          <span className="tech-kicker">
            <Activity size={13} /> ESPACIO DE EVALUACIÓN ACADÉMICA E INGENIERÍA
          </span>
          <h2 className="tech-title">
            Panel técnico: agentes, RAG y trazabilidad
          </h2>
          <p className="tech-subtitle">
            Vista independiente del recorrido del turista para verificar conexión real con Flask, probar los cuatro escenarios de validación, inspeccionar fuentes RAG y auditar trazas.
          </p>
        </div>

        <div className="tech-mode-box">
          <div className="tech-mode-row">
            <Server size={15} />
            <span>Conexión real `GET /api/health`:</span>
            {onRefreshHealth && (
              <button
                type="button"
                className="tech-refresh-btn"
                onClick={onRefreshHealth}
                title="Probar conexión real con Flask"
              >
                <RefreshCw size={13} />
              </button>
            )}
          </div>

          <strong className={`tech-health-state tech-health-state--${backendStatus}`}>
            {backendStatus === 'connected'
              ? `CONECTADO (REAL) · ${backendService}`
              : backendStatus === 'loading'
                ? 'COMPROBANDO SERVIDOR FLASK...'
                : 'DESCONECTADO · FRONTEND EN MODO DEMO'}
          </strong>

          <p className="tech-honesty-note">
            <strong>Operación real activa:</strong> Health check HTTP en puerto 5000.{' '}
            <strong>En simulación local:</strong> Gemini, RAG, Nominatim/ORS y SQLite listos para integrar en siguientes etapas.
          </p>
        </div>
      </header>

      {/* 2. Selector rápido de los 4 Escenarios de Demostración */}
      <section className="tech-card" aria-labelledby="demo-scenarios-heading">
        <div className="tech-card-head">
          <div>
            <h3 id="demo-scenarios-heading" className="subsection-heading">
              Escenarios de prueba y casos generados ({cases.length})
            </h3>
            <p className="docs-subtitle">
              Selecciona cualquiera de los 4 escenarios requeridos (`valido`, `insuficiente`, `contradictorio`, `ajeno`) para inspeccionar su JSON, trazabilidad o vista del viajero.
            </p>
          </div>

          <div className="tech-scenario-top-actions">
            {onResetDemos && (
              <button
                type="button"
                className="btn-secondary-outline"
                onClick={onResetDemos}
              >
                <RotateCcw size={14} />
                <span>Restaurar 4 demos</span>
              </button>
            )}
            {onNavigateSpace && (
              <button
                type="button"
                className="btn-primary-solid"
                onClick={() => onNavigateSpace('trip')}
              >
                <span>Ver este caso en Mi viaje</span>
                <ArrowUpRight size={15} />
              </button>
            )}
          </div>
        </div>

        <div className="scenario-cards-grid">
          {cases.map((item) => {
            const isSelected = item.id === activeCaseId
            return (
              <button
                key={item.id}
                type="button"
                className={`scenario-card ${isSelected ? 'scenario-card--active' : ''
                  }`}
                onClick={() => onSelectCase?.(item.id)}
              >
                <div className="scenario-card-top">
                  <code className="scenario-status-code">
                    {item.validationStatus}
                  </code>
                  <span className="scenario-mode-label">
                    {item.isDemo ? 'Demo' : 'Real'}
                  </span>
                </div>
                <strong>{item.shortLabel || item.title}</strong>
                <span>{item.regionTag}</span>
              </button>
            )
          })}
        </div>
      </section>

      {/* 3. Flujo de Arquitectura Multiagente */}
      <section className="tech-pipeline-strip" aria-label="Flujo multiagente">
        {PIPELINE_NODES.map((node, idx) => {
          const NodeIcon = node.Icon
          return (
            <div key={node.id} className="tech-pipeline-node">
              <div className="tech-pipeline-icon">
                <NodeIcon size={16} />
              </div>
              <div>
                <strong>{node.name}</strong>
                <span>{node.role}</span>
              </div>
              {idx < PIPELINE_NODES.length - 1 && (
                <span className="tech-pipeline-arrow" aria-hidden="true">
                  →
                </span>
              )}
            </div>
          )
        })}
      </section>

      {/* 4. Gestión de Documentos RAG */}
      {onUploadFile && onRemoveDocument && (
        <section className="tech-card">
          <DocumentUploader
            documents={documents}
            onUploadFile={onUploadFile}
            onRemoveDocument={onRemoveDocument}
            loadError={documentsError}
            variant="technical"
          />
        </section>
      )}

      {/* 5. Trazabilidad de Agentes + JSON Estructurado */}
      <div className="tech-audit-grid">
        <section className="tech-card" aria-labelledby="traceability-heading">
          <div className="tech-card-head">
            <div>
              <h3 id="traceability-heading" className="subsection-heading">
                Logs de trazabilidad multiagente
              </h3>
              <p className="docs-subtitle">
                Agente ejecutado, herramienta invocada, fuente consultada, estado y marca de tiempo.
              </p>
            </div>
            <span className="badge-neutral">{logs.length} eventos</span>
          </div>

          {logs.length === 0 ? (
            <p className="chat-empty-msg">
              Sin eventos registrados para este caso.
            </p>
          ) : (
            <div className="trace-rows">
              {logs.map((entry, idx) => {
                const statusStyle =
                  TRACE_STATUS_STYLES[entry.status] || TRACE_STATUS_STYLES.ok

                return (
                  <article key={entry.id} className="trace-row-item">
                    <span className="trace-row-num">
                      {String(idx + 1).padStart(2, '0')}
                    </span>

                    <div className="trace-row-content">
                      <div className="trace-row-header">
                        <div className="trace-agent-group">
                          <Bot size={14} />
                          <strong>{entry.agent}</strong>
                          <code className="trace-tool-code">
                            <Terminal size={11} />
                            {entry.tool}
                          </code>
                        </div>

                        <div className="trace-meta-group">
                          <span
                            className={`tech-status-pill ${statusStyle.className}`}
                          >
                            {statusStyle.label}
                          </span>
                          <time className="trace-time-mono">
                            {entry.timestamp}
                          </time>
                        </div>
                      </div>

                      <div className="trace-source-text">
                        <span>Fuente:</span> <code>{entry.source}</code>
                      </div>

                      {entry.detail && (
                        <p className="trace-detail">{entry.detail}</p>
                      )}
                    </div>
                  </article>
                )
              })}
            </div>
          )}
        </section>

        <aside className="tech-card" aria-label="Salida JSON estructurada">
          <div className="tech-card-head">
            <div>
              <h3 className="subsection-heading">JSON estructurado de la IA</h3>
              <p className="docs-subtitle">
                Estado actual: <code>{activeCase?.validationStatus || '—'}</code>
              </p>
            </div>

            {activeCase?.structuredJson && (
              <button
                type="button"
                className="btn-secondary-outline"
                onClick={handleCopyJson}
              >
                {copied ? <Check size={14} /> : <Copy size={14} />}
                <span>{copied ? 'Copiado' : 'Copiar JSON'}</span>
              </button>
            )}
          </div>

          {activeCase?.structuredJson ? (
            <pre className="tech-json-box">
              <code>{JSON.stringify(activeCase.structuredJson, null, 2)}</code>
            </pre>
          ) : (
            <div className="chat-empty-msg">
              <Code2 size={18} />
              <span>Sin JSON disponible.</span>
            </div>
          )}
        </aside>
      </div>
    </div>
  )
}

export default TraceabilityPanel

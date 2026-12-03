import { useState } from 'react'
import {
  AlertCircle,
  BookOpen,
  Car,
  Check,
  Clock,
  Compass,
  Loader2,
  MapPin,
  MessageSquare,
  PenLine,
  RefreshCw,
  Wallet,
} from 'lucide-react'
import InteractiveRouteMap from './InteractiveRouteMap'

const VALIDATION_MESSAGES = {
  valido: {
    badge: 'Propuesta lista',
    tone: 'status-tag--ok',
    heading: 'Tu ruta recomendada',
  },
  insuficiente: {
    badge: 'Faltan algunos datos',
    tone: 'status-tag--warn',
    heading: 'Necesitamos un par de detalles más para armar tu ruta',
  },
  contradictorio: {
    badge: 'Por ajustar tiempo o presupuesto',
    tone: 'status-tag--conflict',
    heading: 'El tiempo o el presupuesto no alcanzan para todo el recorrido',
  },
  ajeno: {
    badge: 'Tema fuera de viajes',
    tone: 'status-tag--neutral',
    heading: 'Solo podemos ayudarte a planear viajes y paseos',
  },
}

function AnalysisAndItinerary({
  activeCase,
  onConfirmItinerary,
  onRegenerateItinerary,
  isConfirming,
  isRegenerating,
  actionError = '',
  onNavigateSpace,
}) {
  const [selectedStopOrder, setSelectedStopOrder] = useState(1)

  if (!activeCase) {
    return (
      <section className="empty-state-box">
        <Compass size={32} strokeWidth={1.5} />
        <h2>Aún no has creado un viaje</h2>
        <p>
          Cuéntanos a dónde quieres ir en la pantalla principal para ver aquí tu mapa, paradas y presupuesto.
        </p>
        {onNavigateSpace && (
          <button
            type="button"
            className="btn-primary-solid"
            onClick={() => onNavigateSpace('explore')}
          >
            Ir a planear mi viaje
          </button>
        )}
      </section>
    )
  }

  const info =
    VALIDATION_MESSAGES[activeCase.validationStatus] ||
    VALIDATION_MESSAGES.insuficiente
  const itinerary = activeCase.itinerary
  const hasClarifications =
    activeCase.validationStatus !== 'valido' &&
    Array.isArray(activeCase.clarificationQuestions) &&
    activeCase.clarificationQuestions.length > 0

  return (
    <div className="trip-screen">
      {/* Encabezado claro del viaje + barra de acciones principales */}
      <header className="trip-header">
        <div className="trip-header-copy">
          <div className="trip-badges-row">
            <span className={`status-tag ${info.tone}`}>{info.badge}</span>
            {activeCase.isDemo ? (
              <span className="demo-notice-pill" title="Generado con datos de demostración locales">
                Datos de demostración
              </span>
            ) : (
              <span className="real-notice-pill" title="Resultado real del Agente Validador (Gemini) en Flask">
                Análisis real con IA
              </span>
            )}
            {activeCase.regionTag && (
              <span className="trip-region-text">{activeCase.regionTag}</span>
            )}
          </div>

          <h2 className="trip-main-title">
            {itinerary ? itinerary.title : info.heading}
          </h2>

          <p className="trip-lead-text">
            {itinerary?.editorialSubtitle || activeCase.validationSummary}
          </p>
        </div>

        {/* Tres acciones claras cuando existe itinerario: Confirmar, Modificar, Regenerar */}
        {itinerary && (
          <div className="trip-primary-actions">
            {itinerary.confirmed ? (
              <div className="confirmed-pill-large" role="status">
                <Check size={17} strokeWidth={2.5} />
                <span>Viaje confirmado ({itinerary.confirmationCode})</span>
              </div>
            ) : (
              <button
                type="button"
                className="btn-confirm-solid"
                onClick={onConfirmItinerary}
                disabled={isConfirming}
              >
                {isConfirming ? (
                  <>
                    <Loader2 size={17} className="spin-icon" />
                    <span>Guardando tu viaje...</span>
                  </>
                ) : (
                  <>
                    <Check size={17} strokeWidth={2.4} />
                    <span>Confirmar y guardar itinerario</span>
                  </>
                )}
              </button>
            )}

            <div className="trip-secondary-actions">
              {onNavigateSpace && (
                <button
                  type="button"
                  className="btn-secondary-outline"
                  onClick={() => onNavigateSpace('assistant')}
                >
                  <MessageSquare size={15} />
                  <span>Modificar con asistente</span>
                </button>
              )}

              {onRegenerateItinerary && (
                <button
                  type="button"
                  className="btn-secondary-outline"
                  onClick={onRegenerateItinerary}
                  disabled={isRegenerating}
                >
                  {isRegenerating ? (
                    <>
                      <Loader2 size={15} className="spin-icon" />
                      <span>Generando otra opción...</span>
                    </>
                  ) : (
                    <>
                      <RefreshCw size={15} />
                      <span>Regenerar ruta</span>
                    </>
                  )}
                </button>
              )}
            </div>
          </div>
        )}
      </header>

      {actionError && (
        <p className="alert-inline-error" role="alert">
          {actionError}
        </p>
      )}

      {/* Lo que la IA entendió de la solicitud (solo análisis reales) */}
      {!activeCase.isDemo && activeCase.extractedData && (
        <section className="understood-card" aria-label="Lo que entendimos de tu solicitud">
          <h3 className="subsection-heading">Lo que entendimos de tu solicitud</h3>
          <dl className="understood-grid">
            {[
              ['Destino o zona', activeCase.extractedData.destination_or_zone],
              ['Punto de partida', activeCase.extractedData.user_location],
              ['Tiempo disponible', activeCase.extractedData.available_time],
              ['Presupuesto', activeCase.extractedData.budget],
              [
                'Intereses',
                (activeCase.extractedData.interests || []).join(', ') || null,
              ],
              ['En tu foto vimos', activeCase.extractedData.image_findings],
            ]
              .filter(([label, value]) => value || label !== 'En tu foto vimos')
              .map(([label, value]) => (
                <div key={label} className="understood-item">
                  <dt>{label}</dt>
                  <dd>{value || 'No indicado'}</dd>
                </div>
              ))}
          </dl>

          {activeCase.validationStatus === 'valido' && !itinerary && (
            <div className="next-stage-note">
              <Check size={18} strokeWidth={2.4} />
              <p>
                Tu solicitud está lista para planificar. La generación del
                itinerario con mapa, horarios y presupuesto se conectará en la
                siguiente etapa (Agente Planificador).
              </p>
            </div>
          )}
        </section>
      )}
      {hasClarifications && (
        <section
          className="clarification-card"
          role="region"
          aria-label="Detalles por aclarar"
        >
          <div className="clarification-card-head">
            <AlertCircle size={20} />
            <div>
              <h3>Para poder crear tu ruta, ayúdanos con esto:</h3>
              <p>{activeCase.validationSummary}</p>
            </div>
          </div>

          <ol className="clarification-simple-list">
            {activeCase.clarificationQuestions.map((q, idx) => (
              <li key={idx}>{q}</li>
            ))}
          </ol>

          {onNavigateSpace && (
            <div className="clarification-card-actions">
              <button
                type="button"
                className="btn-primary-solid"
                onClick={() => onNavigateSpace('explore')}
              >
                <PenLine size={16} />
                <span>Completar o corregir mis respuestas</span>
              </button>

              <button
                type="button"
                className="btn-secondary-outline"
                onClick={() => onNavigateSpace('assistant')}
              >
                <MessageSquare size={16} />
                <span>Responder en el asistente</span>
              </button>
            </div>
          )}
        </section>
      )}

      {/* Contenido completo del itinerario cuando es válido */}
      {itinerary && (
        <>
          {/* Resumen rápido de tiempo, distancia y gasto */}
          <section className="trip-summary-strip" aria-label="Resumen general del viaje">
            <div className="summary-stat">
              <Clock size={18} />
              <div>
                <span>Duración total</span>
                <strong>{itinerary.totalDuration}</strong>
              </div>
            </div>

            <div className="summary-stat">
              <MapPin size={18} />
              <div>
                <span>Distancia del recorrido</span>
                <strong>{itinerary.totalDistance}</strong>
              </div>
            </div>

            <div className="summary-stat">
              <Wallet size={18} />
              <div>
                <span>Gasto total estimado</span>
                <strong>{itinerary.estimatedBudget}</strong>
              </div>
            </div>
          </section>

          {/* Vista principal: Paradas paso a paso + Mapa interactivo */}
          <div className="trip-main-layout">
            <div className="trip-stops-column">
              <h3 className="subsection-heading">
                Paradas de tu recorrido ({itinerary.stops.length})
              </h3>

              <ol className="stops-list">
                {itinerary.stops.map((stop) => {
                  const isSelected = selectedStopOrder === stop.order
                  return (
                    <li
                      key={stop.order}
                      role="button"
                      tabIndex={0}
                      className={`stop-card ${
                        isSelected ? 'stop-card--active' : ''
                      }`}
                      onClick={() => setSelectedStopOrder(stop.order)}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter' || e.key === ' ') {
                          e.preventDefault()
                          setSelectedStopOrder(stop.order)
                        }
                      }}
                    >
                      <div className="stop-card-top">
                        <span className="stop-number">Parada {stop.order}</span>
                        <span className="stop-schedule">
                          <Clock size={13} />
                          {stop.timeSlot}
                        </span>
                      </div>

                      <h4 className="stop-name">{stop.name}</h4>

                      {stop.image && (
                        <img
                          src={stop.image}
                          alt={stop.name}
                          loading="lazy"
                          className="stop-photo"
                        />
                      )}

                      <p className="stop-desc">{stop.description}</p>

                      <div className="stop-practical-grid">
                        <div className="practical-item">
                          <MapPin size={14} />
                          <span>{stop.distanceFromPrev}</span>
                        </div>
                        {stop.transportMode && (
                          <div className="practical-item">
                            <Car size={14} />
                            <span>{stop.transportMode}</span>
                          </div>
                        )}
                        <div className="practical-item">
                          <Wallet size={14} />
                          <strong>{stop.estimatedCost}</strong>
                        </div>
                      </div>

                      {stop.sources?.length > 0 && (
                        <div className="stop-source-note">
                          <BookOpen size={13} />
                          <span>
                            Fuente consultada: {stop.sources.join(' · ')}
                          </span>
                        </div>
                      )}
                    </li>
                  )
                })}
              </ol>
            </div>

            <aside className="trip-map-column">
              <InteractiveRouteMap
                originPoint={itinerary.originPoint}
                stops={itinerary.stops}
                selectedStopOrder={selectedStopOrder}
                onSelectStop={setSelectedStopOrder}
                totalDistance={itinerary.totalDistance}
                totalDuration={itinerary.totalDuration}
              />
            </aside>
          </div>

          {/* Presupuesto desglosado + Fuentes de respaldo + Confirmación inferior */}
          <section
            className="trip-bottom-grid"
            aria-label="Presupuesto desglosado y respaldo"
          >
            <div className="budget-breakdown-card">
              <h3 className="subsection-heading">Presupuesto desglosado</h3>
              <ul className="budget-rows">
                {(itinerary.budgetBreakdown || []).map((row, idx) => (
                  <li key={idx} className="budget-row">
                    <span>{row.concept}</span>
                    <strong>{row.amount}</strong>
                  </li>
                ))}
              </ul>
              <div className="budget-total-row">
                <div>
                  <strong>Total estimado del viaje</strong>
                  {itinerary.userBudgetRef && (
                    <span>Tu referencia: {itinerary.userBudgetRef}</span>
                  )}
                </div>
                <strong className="budget-total-figure">
                  {itinerary.estimatedBudget}
                </strong>
              </div>
            </div>

            <div className="sources-and-save-card">
              <h3 className="subsection-heading">
                Documentos de respaldo utilizados
              </h3>
              <p className="sources-helper">
                Los horarios, precios y recomendaciones de esta propuesta se verificaron en:
              </p>
              <ul className="cited-files-list">
                {itinerary.citedSources.map((src, idx) => (
                  <li key={idx}>
                    <BookOpen size={14} />
                    <span>{src}</span>
                  </li>
                ))}
              </ul>

              <div className="save-trip-box">
                {itinerary.confirmed ? (
                  <div className="saved-confirmation-alert" role="status">
                    <Check size={20} strokeWidth={2.5} />
                    <div>
                      <strong>¡Tu itinerario ya quedó confirmado y guardado!</strong>
                      <p>
                        Código: <code>{itinerary.confirmationCode}</code> · Hora:{' '}
                        {itinerary.confirmedAt}
                      </p>
                    </div>
                  </div>
                ) : (
                  <div className="save-prompt-block">
                    <p>
                      ¿Te gusta esta ruta? Confírmala para guardarla como tu plan definitivo, o cámbiala si quieres ajustar algo.
                    </p>
                    <div className="save-prompt-buttons">
                      <button
                        type="button"
                        className="btn-confirm-solid"
                        onClick={onConfirmItinerary}
                        disabled={isConfirming}
                      >
                        <Check size={16} />
                        <span>
                          {isConfirming
                            ? 'Confirmando...'
                            : 'Confirmar y guardar itinerario'}
                        </span>
                      </button>

                      {onNavigateSpace && (
                        <button
                          type="button"
                          className="btn-link-subtle"
                          onClick={() => onNavigateSpace('explore')}
                        >
                          <PenLine size={14} />
                          <span>Editar respuestas iniciales</span>
                        </button>
                      )}
                    </div>
                  </div>
                )}
              </div>
            </div>
          </section>
        </>
      )}
    </div>
  )
}

export default AnalysisAndItinerary

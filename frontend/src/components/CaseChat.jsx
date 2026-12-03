import { useEffect, useRef, useState } from 'react'
import { ArrowLeft, Loader2, MapPin, Send, Sparkles } from 'lucide-react'

const QUICK_QUESTIONS = [
  '¿Qué opciones bajo techo me recomiendas si llueve?',
  '¿Cómo puedo gastar menos dinero en este recorrido?',
  '¿Cuánto hay que caminar y qué transporte conviene usar?',
]

function CaseChat({ activeCase, onSendMessage, isSending, onNavigateSpace }) {
  const [messageText, setMessageText] = useState('')
  const messagesEndRef = useRef(null)

  const messages = activeCase?.chatHistory || []

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({
      behavior: 'smooth',
      block: 'nearest',
    })
  }, [messages.length])

  const handleSubmit = async (event) => {
    event.preventDefault()
    const trimmed = messageText.trim()
    if (!trimmed || isSending) return
    setMessageText('')
    await onSendMessage(trimmed)
  }

  const handleQuickQuestion = async (question) => {
    if (isSending) return
    await onSendMessage(question)
  }

  return (
    <div className="assistant-screen">
      <header className="assistant-header">
        <div>
          <h2 className="trip-main-title">Asistente de viaje</h2>
          <p className="trip-lead-text">
            Pregunta dudas sobre horarios, pide planes alternativos por clima o ajusta tu presupuesto.
          </p>
        </div>

        {onNavigateSpace && (
          <button
            type="button"
            className="btn-secondary-outline"
            onClick={() => onNavigateSpace('trip')}
          >
            <ArrowLeft size={15} />
            <span>Volver a Mi viaje</span>
          </button>
        )}
      </header>

      {activeCase && (
        <div className="assistant-trip-bar">
          <div className="assistant-trip-info">
            <MapPin size={16} />
            <div>
              <strong>
                Viaje actual: {activeCase.itinerary?.title || activeCase.title}
              </strong>
              {activeCase.formSnapshot?.currentLocation && (
                <span>
                  {' '}
                  · Salida desde {activeCase.formSnapshot.currentLocation}
                </span>
              )}
            </div>
          </div>

          {activeCase.isDemo && (
            <span className="demo-notice-pill">Modo demostración</span>
          )}
        </div>
      )}

      <div className="assistant-suggestions" aria-label="Preguntas rápidas">
        <span className="suggestions-label">Preguntas frecuentes:</span>
        <div className="suggestions-chips">
          {QUICK_QUESTIONS.map((q) => (
            <button
              key={q}
              type="button"
              className="suggestion-chip"
              disabled={isSending}
              onClick={() => handleQuickQuestion(q)}
            >
              <Sparkles size={13} />
              <span>{q}</span>
            </button>
          ))}
        </div>
      </div>

      <section className="chat-box" aria-label="Conversación con el asistente">
        <div className="chat-messages-area" role="log" aria-live="polite">
          {messages.length === 0 ? (
            <p className="chat-empty-msg">
              Escribe tu primera pregunta abajo o elige una de las sugerencias.
            </p>
          ) : (
            messages.map((msg) => {
              const isUser = msg.role === 'user'
              return (
                <div
                  key={msg.id}
                  className={`chat-row ${isUser ? 'chat-row--user' : 'chat-row--assistant'
                    }`}
                >
                  <div
                    className={`chat-card ${isUser ? 'chat-card--user' : 'chat-card--assistant'
                      }`}
                  >
                    <div className="chat-card-meta">
                      <strong>{isUser ? 'Tú' : 'Asistente de viaje'}</strong>
                      <time>{msg.timestamp}</time>
                    </div>
                    <p>{msg.content}</p>
                  </div>
                </div>
              )
            })
          )}

          {isSending && (
            <div className="chat-row chat-row--assistant">
              <div className="chat-card chat-card--assistant chat-card--loading">
                <Loader2 size={15} className="spin-icon" />
                <span>Revisando tu itinerario para responderte...</span>
              </div>
            </div>
          )}
          <div ref={messagesEndRef} />
        </div>

        <form onSubmit={handleSubmit} className="chat-composer">
          <input
            type="text"
            placeholder="Escribe aquí lo que quieras consultar o cambiar de tu ruta..."
            value={messageText}
            onChange={(e) => setMessageText(e.target.value)}
            disabled={isSending || !activeCase}
            aria-label="Mensaje para el asistente de viaje"
          />
          <button
            type="submit"
            className="btn-primary-solid"
            disabled={isSending || !messageText.trim() || !activeCase}
          >
            <span>Enviar</span>
            <Send size={15} />
          </button>
        </form>
      </section>
    </div>
  )
}

export default CaseChat

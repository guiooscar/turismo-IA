import { useRef, useState } from 'react'
import {
  Camera,
  Check,
  ChevronDown,
  ChevronUp,
  Loader2,
  RotateCcw,
  Sparkles,
  Trash2,
} from 'lucide-react'

const ACTIVITY_OPTIONS = [
  'Historia',
  'Gastronomía',
  'Café',
  'Miradores',
  'Naturaleza',
  'Museos',
]

const TIME_SUGGESTIONS = ['Medio día (4 horas)', '6 horas', 'Todo el día (8 horas)']
const BUDGET_SUGGESTIONS = ['$80.000 COP', '$180.000 COP', '$350.000 COP']

function CaseForm({
  formValues,
  onChangeField,
  onSubmit,
  onResetBlank,
  isAnalyzing,
  errorMessage = '',
  optionalDocsSlot = null,
}) {
  const fileInputRef = useRef(null)
  const [showExtras, setShowExtras] = useState(false)

  const handleImageSelect = (event) => {
    const file = event.target.files?.[0]
    if (!file) return

    const reader = new FileReader()
    reader.onload = () => {
      onChangeField('imagePreview', reader.result)
      onChangeField('imageName', file.name)
      setShowExtras(true)
    }
    reader.readAsDataURL(file)
  }

  const handleRemoveImage = () => {
    onChangeField('imagePreview', null)
    onChangeField('imageName', '')
    if (fileInputRef.current) {
      fileInputRef.current.value = ''
    }
  }

  const handleToggleActivity = (activity) => {
    const currentList = (formValues.interests || '')
      .split(',')
      .map((item) => item.trim())
      .filter(Boolean)

    const exists = currentList.some(
      (item) => item.toLowerCase() === activity.toLowerCase()
    )

    const updated = exists
      ? currentList.filter(
        (item) => item.toLowerCase() !== activity.toLowerCase()
      )
      : [...currentList, activity]

    onChangeField('interests', updated.join(', '))
  }

  const handleFormSubmit = (event) => {
    event.preventDefault()
    onSubmit()
  }

  const isExtrasExpanded = showExtras || Boolean(formValues.imagePreview)

  return (
    <section className="planner-card" aria-labelledby="planner-form-title">
      <div className="planner-card-head">
        <div>
          <h2 id="planner-form-title" className="section-title">
            Planea tu recorrido en un minuto
          </h2>
          <p className="section-subtitle">
            Responde estas preguntas sencillas y armaremos tu ruta paso a paso.
          </p>
        </div>

        <button
          type="button"
          className="btn-link-subtle"
          onClick={onResetBlank}
          title="Borrar respuestas para empezar de nuevo"
        >
          <RotateCcw size={14} />
          <span>Limpiar todo</span>
        </button>
      </div>

      <form onSubmit={handleFormSubmit} className="simple-trip-form">
        {/* 1. ¿Qué quieres conocer o experimentar? */}
        <div className="form-question">
          <label htmlFor="experience-description" className="question-label">
            <span className="question-step">1</span>
            <span>¿Qué quieres conocer o experimentar?</span>
          </label>
          <textarea
            id="experience-description"
            rows={3}
            placeholder="Ejemplo: Quiero caminar por el centro histórico, conocer un museo tranquilo, tomar buen café y ver el atardecer..."
            value={formValues.description}
            onChange={(e) => onChangeField('description', e.target.value)}
            required
          />
        </div>

        {/* 2. ¿Desde dónde comienzas? */}
        <div className="form-question">
          <label htmlFor="current-location" className="question-label">
            <span className="question-step">2</span>
            <span>¿Desde dónde comienzas?</span>
          </label>
          <input
            id="current-location"
            type="text"
            placeholder="Ejemplo: Centro Internacional, Bogotá o el nombre de tu barrio/hotel"
            value={formValues.currentLocation}
            onChange={(e) => onChangeField('currentLocation', e.target.value)}
          />
        </div>

        {/* 3 y 4. Tiempo y Presupuesto */}
        <div className="form-two-columns">
          <div className="form-question">
            <label htmlFor="available-time" className="question-label">
              <span className="question-step">3</span>
              <span>¿Cuánto tiempo tienes?</span>
            </label>
            <input
              id="available-time"
              type="text"
              placeholder="Ej. 6 horas"
              value={formValues.availableTime}
              onChange={(e) => onChangeField('availableTime', e.target.value)}
            />
            <div className="quick-picks" aria-label="Opciones rápidas de tiempo">
              {TIME_SUGGESTIONS.map((item) => (
                <button
                  key={item}
                  type="button"
                  className={`quick-pick-btn ${formValues.availableTime === item
                    ? 'quick-pick-btn--selected'
                    : ''
                    }`}
                  onClick={() => onChangeField('availableTime', item)}
                >
                  {item}
                </button>
              ))}
            </div>
          </div>

          <div className="form-question">
            <label htmlFor="approx-budget" className="question-label">
              <span className="question-step">4</span>
              <span>¿Cuál es tu presupuesto?</span>
            </label>
            <input
              id="approx-budget"
              type="text"
              placeholder="Ej. $180.000 COP"
              value={formValues.budget}
              onChange={(e) => onChangeField('budget', e.target.value)}
            />
            <div
              className="quick-picks"
              aria-label="Opciones rápidas de presupuesto"
            >
              {BUDGET_SUGGESTIONS.map((item) => (
                <button
                  key={item}
                  type="button"
                  className={`quick-pick-btn ${formValues.budget === item ? 'quick-pick-btn--selected' : ''
                    }`}
                  onClick={() => onChangeField('budget', item)}
                >
                  {item}
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* 5. ¿Qué actividades te interesan? */}
        <div className="form-question">
          <label htmlFor="travel-interests" className="question-label">
            <span className="question-step">5</span>
            <span>¿Qué actividades te interesan?</span>
          </label>
          <div className="activity-pills" role="group" aria-label="Actividades">
            {ACTIVITY_OPTIONS.map((act) => {
              const isSelected = (formValues.interests || '')
                .toLowerCase()
                .includes(act.toLowerCase())
              return (
                <button
                  key={act}
                  type="button"
                  className={`activity-pill ${isSelected ? 'activity-pill--active' : ''
                    }`}
                  onClick={() => handleToggleActivity(act)}
                >
                  {isSelected && <Check size={14} strokeWidth={2.4} />}
                  <span>{act}</span>
                </button>
              )
            })}
          </div>
          <input
            id="travel-interests"
            type="text"
            placeholder="O escribe otros gustos: fotografía, mercados locales, caminatas suaves..."
            value={formValues.interests}
            onChange={(e) => onChangeField('interests', e.target.value)}
          />
        </div>

        {/* Bloque progresivo opcional: foto de inspiración y guías propias */}
        <div className="optional-extras-box">
          <button
            type="button"
            className="optional-toggle-btn"
            onClick={() => setShowExtras((prev) => !prev)}
            aria-expanded={isExtrasExpanded}
          >
            <span>
              Opcional: agregar foto de inspiración o folletos propios
            </span>
            {isExtrasExpanded ? (
              <ChevronUp size={16} />
            ) : (
              <ChevronDown size={16} />
            )}
          </button>

          {isExtrasExpanded && (
            <div className="optional-extras-content">
              <div className="photo-inspiration-block">
                <input
                  ref={fileInputRef}
                  id="reference-image"
                  type="file"
                  accept="image/*"
                  onChange={handleImageSelect}
                  className="sr-only-input"
                />

                {formValues.imagePreview ? (
                  <div className="photo-preview-row">
                    <img
                      src={formValues.imagePreview}
                      alt={`Vista previa de ${formValues.imageName || 'imagen seleccionada'
                        }`}
                      className="photo-preview-img"
                    />
                    <div className="photo-preview-info">
                      <strong>{formValues.imageName || 'Foto cargada'}</strong>
                      <span>Se tendrá en cuenta como inspiración del viaje.</span>
                      <button
                        type="button"
                        className="btn-remove-photo"
                        onClick={handleRemoveImage}
                      >
                        <Trash2 size={14} />
                        <span>Quitar foto</span>
                      </button>
                    </div>
                  </div>
                ) : (
                  <label htmlFor="reference-image" className="photo-upload-label">
                    <Camera size={18} />
                    <div>
                      <strong>Subir una foto de inspiración (opcional)</strong>
                      <span>
                        Si viste una postal o lugar parecido a lo que buscas, súbelo aquí.
                      </span>
                    </div>
                  </label>
                )}
              </div>

              {optionalDocsSlot && (
                <div className="optional-docs-slot">{optionalDocsSlot}</div>
              )}
            </div>
          )}
        </div>

        {/* Acción principal */}
        <div className="form-submit-area">
          {errorMessage && (
            <p className="alert-inline-error" role="alert">
              {errorMessage}
            </p>
          )}
          <button
            type="submit"
            className="btn-primary-large"
            disabled={isAnalyzing}
          >
            {isAnalyzing ? (
              <>
                <Loader2 size={19} className="spin-icon" />
                <span>Revisando tu solicitud con inteligencia artificial...</span>
              </>
            ) : (
              <>
                <Sparkles size={18} />
                <span>Crear mi itinerario</span>
              </>
            )}
          </button>
        </div>
      </form>
    </section>
  )
}

export default CaseForm

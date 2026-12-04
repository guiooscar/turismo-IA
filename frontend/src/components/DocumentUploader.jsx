import { useRef, useState } from 'react'
import { CheckCircle2, FileText, FileUp, Loader2, X } from 'lucide-react'

const ALLOWED_EXTENSIONS = ['pdf', 'txt', 'csv']

function DocumentUploader({
  documents,
  onUploadFile,
  onRemoveDocument,
  loadError = '',
  variant = 'simple',
}) {
  const docInputRef = useRef(null)
  const [uploading, setUploading] = useState(false)
  const [uploadingName, setUploadingName] = useState('')
  const [uploadFeedback, setUploadFeedback] = useState('')

  const inputId = `doc-upload-${variant}`

  const handleFileChange = async (event) => {
    const selectedFiles = Array.from(event.target.files || [])
    if (selectedFiles.length === 0) return

    setUploadFeedback('')
    setUploading(true)

    try {
      for (const file of selectedFiles) {
        const ext = file.name.split('.').pop()?.toLowerCase() || ''
        if (!ALLOWED_EXTENSIONS.includes(ext)) {
          setUploadFeedback(
            `El archivo "${file.name}" no es compatible. Usa únicamente archivos .pdf, .txt o .csv.`
          )
          continue
        }
        setUploadingName(file.name)
        try {
          await onUploadFile(file)
        } catch (err) {
          setUploadFeedback(
            err?.message || `No se pudo subir ni indexar "${file.name}".`
          )
        }
      }
    } finally {
      setUploading(false)
      setUploadingName('')
      if (docInputRef.current) {
        docInputRef.current.value = ''
      }
    }
  }

  return (
    <div className={`docs-uploader docs-uploader--${variant}`}>
      <div className="docs-uploader-head">
        <div>
          <h3 className="docs-title">
            {variant === 'technical'
              ? 'Fuentes documentales RAG (.pdf, .txt, .csv)'
              : 'Guías, tarifas o notas propias'}
          </h3>
          <p className="docs-subtitle">
            {variant === 'technical'
              ? 'Documentos indexados que respaldan horarios, tarifas y citas del itinerario.'
              : 'Puedes subir folletos o listas de precios (.pdf, .txt, .csv) para usarlos en tu ruta.'}
          </p>
        </div>
        <span className="badge-neutral">{documents.length} archivos</span>
      </div>

      <div className="docs-upload-row">
        <input
          ref={docInputRef}
          id={inputId}
          type="file"
          accept=".pdf,.txt,.csv"
          multiple
          onChange={handleFileChange}
          disabled={uploading}
          className="sr-only-input"
        />
        <label htmlFor={inputId} className="btn-secondary-outline">
          {uploading ? (
            <>
              <Loader2 size={15} className="spin-icon" />
              <span>Procesando “{uploadingName}”...</span>
            </>
          ) : (
            <>
              <FileUp size={15} />
              <span>Subir documento (.pdf, .txt, .csv)</span>
            </>
          )}
        </label>
      </div>

      {(uploadFeedback || loadError) && (
        <p className="alert-inline-error" role="alert">
          {uploadFeedback || loadError}
        </p>
      )}

      {documents.length > 0 && (
        <ul className="docs-list" aria-label="Documentos disponibles">
          {documents.map((doc) => (
            <li key={doc.id} className="docs-list-item">
              <div className="docs-item-info">
                <span className="docs-ext-tag">{doc.type}</span>
                <div>
                  <span className="docs-filename">
                    <FileText
                      size={13}
                      style={{ display: 'inline', marginRight: 5 }}
                    />
                    {doc.name}
                  </span>
                  <span className="docs-meta">
                    {typeof doc.chunkCount === 'number'
                      ? `${doc.chunkCount} fragmentos indexados · ${
                          doc.origin === 'precargado'
                            ? 'Precargado (data/)'
                            : 'Subido por usuario'
                        }`
                      : doc.status}
                  </span>
                </div>
              </div>

              <div className="docs-item-right">
                <CheckCircle2 size={14} className="docs-ok-icon" />
                <button
                  type="button"
                  className="btn-icon-subtle"
                  onClick={() => onRemoveDocument(doc.id)}
                  aria-label={`Quitar ${doc.name}`}
                  title="Quitar documento"
                >
                  <X size={15} />
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

export default DocumentUploader

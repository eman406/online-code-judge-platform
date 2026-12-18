export default function Input({ id, label, hint, error, className = '', ...props }) {
  const hintId = hint ? `${id}-hint` : undefined
  const errorId = error ? `${id}-error` : undefined
  return (
    <div className={`field ${className}`.trim()}>
      {label && <label className="field__label" htmlFor={id}>{label}</label>}
      <input className={`field__control${error ? ' field__control--error' : ''}`} id={id} aria-invalid={error ? 'true' : undefined} aria-describedby={[hintId, errorId].filter(Boolean).join(' ') || undefined} {...props} />
      {hint && <span className="field__hint" id={hintId}>{hint}</span>}
      {error && <span className="field__error" id={errorId}>{error}</span>}
    </div>
  )
}

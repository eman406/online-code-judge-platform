export default function Loading({ label = 'Loading', className = '' }) {
  return <div className={`loading ${className}`.trim()} role="status" aria-live="polite"><span className="loading__spinner" aria-hidden="true" /><span>{label}</span></div>
}

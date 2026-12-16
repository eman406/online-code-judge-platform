export default function Card({ title, description, action, className = '', children }) {
  return (
    <section className={`card ${className}`.trim()}>
      {(title || description || action) && <header className="card__header"><div>{title && <h2 className="card__title">{title}</h2>}{description && <p className="card__description">{description}</p>}</div>{action}</header>}
      {children}
    </section>
  )
}

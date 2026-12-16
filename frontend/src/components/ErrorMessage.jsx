export default function ErrorMessage({ title = 'Something went wrong', children, role = 'alert' }) {
  return <div className="message message--error" role={role}><span className="message__icon" aria-hidden="true">!</span><div><strong>{title}</strong>{children && <p>{children}</p>}</div></div>
}

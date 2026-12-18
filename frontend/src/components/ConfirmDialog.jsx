import Button from './Button.jsx'

export default function ConfirmDialog({ title, children, confirmLabel = 'Confirm', destructive = false, busy = false, onCancel, onConfirm }) {
  return <div className="dialog-backdrop"><section className="confirm-dialog" role="dialog" aria-modal="true" aria-labelledby="dialog-title"><h2 id="dialog-title">{title}</h2><div className="confirm-dialog__body">{children}</div><div className="confirm-dialog__actions"><Button variant="secondary" onClick={onCancel} disabled={busy}>Cancel</Button><Button variant={destructive ? 'danger' : 'primary'} onClick={onConfirm} disabled={busy}>{busy ? 'Please wait…' : confirmLabel}</Button></div></section></div>
}

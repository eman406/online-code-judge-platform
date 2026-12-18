import { useState } from 'react'
import { Link } from 'react-router-dom'
import Button from '../components/Button.jsx'
import ErrorMessage from '../components/ErrorMessage.jsx'
import Input from '../components/Input.jsx'
import { authApi } from '../services/authApi.js'

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    setNotice('')
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      setError('Enter a valid email address.')
      return
    }
    setBusy(true)
    try {
      const res = await authApi.forgotPassword(email.trim())
      setNotice(res?.message || 'If an active account exists for that email, a password reset link has been sent.')
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="auth-card">
      <p className="eyebrow">Account recovery</p>
      <h2>Forgot your password?</h2>
      <p className="auth-card__intro">Enter your email address and we will send a single-use reset link.</p>
      {notice && <p className="form-success" role="status">{notice}</p>}
      {error && <ErrorMessage title="Request failed">{error}</ErrorMessage>}
      <form className="auth-form" onSubmit={handleSubmit} noValidate>
        <Input
          id="forgot-email"
          label="Email address"
          type="email"
          autoComplete="email"
          placeholder="you@example.com"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
        />
        <Button type="submit" className="auth-submit" disabled={busy}>
          {busy ? 'Sending link…' : 'Send reset link'}
        </Button>
      </form>
      <p className="auth-switch">
        Remembered your password? <Link to="/login">Sign in</Link>
      </p>
    </div>
  )
}

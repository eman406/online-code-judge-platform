import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import Button from '../components/Button.jsx'
import ErrorMessage from '../components/ErrorMessage.jsx'
import Input from '../components/Input.jsx'
import { authApi } from '../services/authApi.js'

export default function VerifyEmailPage() {
  const [searchParams] = useSearchParams()
  const initialToken = searchParams.get('token') || ''
  const [token, setToken] = useState(initialToken)
  const [resendEmail, setResendEmail] = useState('')
  const [statusMessage, setStatusMessage] = useState('')
  const [errorMessage, setErrorMessage] = useState('')
  const [busy, setBusy] = useState(false)
  const [resendBusy, setResendBusy] = useState(false)

  useEffect(() => {
    if (!initialToken) return
    let active = true
    setBusy(true)
    authApi.verifyEmail(initialToken)
      .then((res) => {
        if (active) setStatusMessage(res?.message || 'Email verified successfully.')
      })
      .catch((err) => {
        if (active) setErrorMessage(err.message)
      })
      .finally(() => {
        if (active) setBusy(false)
      })
    return () => { active = false }
  }, [initialToken])

  async function handleVerify(event) {
    event.preventDefault()
    setErrorMessage('')
    setStatusMessage('')
    if (token.trim().length < 16) {
      setErrorMessage('Enter a valid verification token (at least 16 characters).')
      return
    }
    setBusy(true)
    try {
      const res = await authApi.verifyEmail(token.trim())
      setStatusMessage(res?.message || 'Email verified successfully.')
    } catch (err) {
      setErrorMessage(err.message)
    } finally {
      setBusy(false)
    }
  }

  async function handleResend(event) {
    event.preventDefault()
    setErrorMessage('')
    setStatusMessage('')
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(resendEmail.trim())) {
      setErrorMessage('Enter a valid email address to resend verification.')
      return
    }
    setResendBusy(true)
    try {
      const res = await authApi.resendVerification(resendEmail.trim())
      setStatusMessage(res?.message || 'If an unverified account exists for that email, a verification link has been sent.')
    } catch (err) {
      setErrorMessage(err.message)
    } finally {
      setResendBusy(false)
    }
  }

  return (
    <div className="auth-card">
      <p className="eyebrow">Account verification</p>
      <h2>Verify your email address</h2>
      <p className="auth-card__intro">Confirm your email using the verification token sent to your inbox.</p>
      {statusMessage && <p className="form-success" role="status">{statusMessage}</p>}
      {errorMessage && <ErrorMessage title="Verification error">{errorMessage}</ErrorMessage>}

      <form className="auth-form" onSubmit={handleVerify} noValidate>
        <Input
          id="verify-token"
          label="Verification token"
          type="text"
          placeholder="Paste verification token"
          value={token}
          onChange={(event) => setToken(event.target.value)}
        />
        <Button type="submit" className="auth-submit" disabled={busy}>
          {busy ? 'Verifying…' : 'Verify email'}
        </Button>
      </form>

      <form className="auth-form" onSubmit={handleResend} noValidate style={{ marginTop: '16px' }}>
        <Input
          id="resend-email"
          label="Need a new link? Email address"
          type="email"
          placeholder="you@example.com"
          value={resendEmail}
          onChange={(event) => setResendEmail(event.target.value)}
        />
        <Button type="submit" variant="secondary" className="auth-submit" disabled={resendBusy}>
          {resendBusy ? 'Sending…' : 'Resend verification email'}
        </Button>
      </form>

      <p className="auth-switch">
        <Link to="/login">Back to sign in</Link>
      </p>
    </div>
  )
}

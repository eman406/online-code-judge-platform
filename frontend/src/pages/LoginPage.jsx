import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import Button from '../components/Button.jsx'
import ErrorMessage from '../components/ErrorMessage.jsx'
import Input from '../components/Input.jsx'
import { useAuth } from '../auth/AuthContext.jsx'

export default function LoginPage() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [form, setForm] = useState({ email: '', password: '' })
  const [errors, setErrors] = useState({})
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)

  async function handleSubmit(event) {
    event.preventDefault()
    const nextErrors = {}
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email.trim())) nextErrors.email = 'Enter a valid email address.'
    if (!form.password) nextErrors.password = 'Enter your password.'
    setErrors(nextErrors)
    setMessage('')
    if (Object.keys(nextErrors).length) return
    setBusy(true)
    try {
      await login(form.email.trim(), form.password)
      navigate(location.state?.from?.pathname || '/dashboard', { replace: true })
    } catch (error) {
      setMessage(error.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="auth-card">
      <p className="eyebrow">Welcome back</p>
      <h2>Sign in to your workspace</h2>
      <p className="auth-card__intro">Continue your practice and keep making progress.</p>
      {location.state?.notice && <p className="form-success" role="status">{location.state.notice}</p>}
      {message && <ErrorMessage title="Sign in failed">{message}</ErrorMessage>}
      <form className="auth-form" onSubmit={handleSubmit} noValidate>
        <Input
          id="login-email"
          label="Email address"
          type="email"
          autoComplete="email"
          placeholder="you@example.com"
          value={form.email}
          error={errors.email}
          onChange={(event) => setForm({ ...form, email: event.target.value })}
        />
        <Input
          id="login-password"
          label="Password"
          type="password"
          autoComplete="current-password"
          placeholder="Enter your password"
          value={form.password}
          error={errors.password}
          onChange={(event) => setForm({ ...form, password: event.target.value })}
        />
        <Button type="submit" className="auth-submit" disabled={busy}>
          {busy ? 'Signing in…' : 'Sign in'} <span aria-hidden="true">→</span>
        </Button>
      </form>
      <p className="auth-switch">
        <Link to="/forgot-password">Forgot password?</Link> · <Link to="/verify-email">Verify email</Link>
      </p>
      <p className="auth-switch">
        New to CodeJudge? <Link to="/register">Create a student account</Link>
      </p>
      <p className="auth-note">Teacher and administrator roles are assigned by a platform administrator.</p>
    </div>
  )
}

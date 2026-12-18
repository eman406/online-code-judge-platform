import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import Button from '../components/Button.jsx'
import ErrorMessage from '../components/ErrorMessage.jsx'
import Input from '../components/Input.jsx'
import { useAuth } from '../auth/AuthContext.jsx'

export default function RegisterPage() {
  const { register } = useAuth()
  const navigate = useNavigate()
  const [form, setForm] = useState({ fullName: '', email: '', password: '', confirmPassword: '' })
  const [errors, setErrors] = useState({})
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)

  async function handleSubmit(event) {
    event.preventDefault()
    const nextErrors = {}
    if (form.fullName.trim().length < 2) nextErrors.fullName = 'Enter your name (at least 2 characters).'
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email.trim())) nextErrors.email = 'Enter a valid email address.'
    if (form.password.length < 8) nextErrors.password = 'Use at least 8 characters.'
    if (form.password.length > 128) nextErrors.password = 'Password must be 128 characters or fewer.'
    if (form.confirmPassword !== form.password) nextErrors.confirmPassword = 'Passwords do not match.'
    setErrors(nextErrors)
    setMessage('')
    if (Object.keys(nextErrors).length) return
    setBusy(true)
    try {
      await register(form.fullName.trim(), form.email.trim(), form.password)
      navigate('/login', {
        replace: true,
        state: {
          notice: 'Account created. A verification email has been sent—your account may require email verification before signing in.',
        },
      })
    } catch (error) {
      setMessage(error.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="auth-card">
      <p className="eyebrow">Start practicing</p>
      <h2>Create your student account</h2>
      <p className="auth-card__intro">Join the platform and make space for steady progress.</p>
      {message && <ErrorMessage title="Registration failed">{message}</ErrorMessage>}
      <form className="auth-form" onSubmit={handleSubmit} noValidate>
        <Input
          id="register-name"
          label="Full name"
          type="text"
          autoComplete="name"
          placeholder="Your name"
          maxLength={150}
          value={form.fullName}
          error={errors.fullName}
          onChange={(event) => setForm({ ...form, fullName: event.target.value })}
        />
        <Input
          id="register-email"
          label="Email address"
          type="email"
          autoComplete="email"
          placeholder="you@example.com"
          value={form.email}
          error={errors.email}
          onChange={(event) => setForm({ ...form, email: event.target.value })}
        />
        <Input
          id="register-password"
          label="Password"
          type="password"
          autoComplete="new-password"
          placeholder="At least 8 characters"
          maxLength={128}
          value={form.password}
          error={errors.password}
          onChange={(event) => setForm({ ...form, password: event.target.value })}
        />
        <Input
          id="register-confirm"
          label="Confirm password"
          type="password"
          autoComplete="new-password"
          placeholder="Enter your password again"
          value={form.confirmPassword}
          error={errors.confirmPassword}
          onChange={(event) => setForm({ ...form, confirmPassword: event.target.value })}
        />
        <Button type="submit" className="auth-submit" disabled={busy}>
          {busy ? 'Creating account…' : 'Create account'} <span aria-hidden="true">→</span>
        </Button>
      </form>
      <p className="auth-switch">
        Already registered? <Link to="/login">Sign in</Link>
      </p>
      <p className="auth-note">Registration creates a student account and sends a verification email.</p>
    </div>
  )
}

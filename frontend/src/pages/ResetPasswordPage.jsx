import { useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import Button from '../components/Button.jsx'
import ErrorMessage from '../components/ErrorMessage.jsx'
import Input from '../components/Input.jsx'
import { authApi } from '../services/authApi.js'

export default function ResetPasswordPage() {
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()
  const [token, setToken] = useState(searchParams.get('token') || '')
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [errors, setErrors] = useState({})
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)

  async function handleSubmit(event) {
    event.preventDefault()
    const nextErrors = {}
    if (token.trim().length < 16) nextErrors.token = 'Enter a valid reset token.'
    if (newPassword.length < 8) nextErrors.newPassword = 'Use at least 8 characters.'
    if (newPassword.length > 128) nextErrors.newPassword = 'Password must be 128 characters or fewer.'
    if (confirmPassword !== newPassword) nextErrors.confirmPassword = 'Passwords do not match.'
    setErrors(nextErrors)
    setMessage('')
    if (Object.keys(nextErrors).length) return
    setBusy(true)
    try {
      await authApi.resetPassword(token.trim(), newPassword)
      navigate('/login', {
        replace: true,
        state: { notice: 'Password reset successfully. Sign in with your new password.' },
      })
    } catch (err) {
      setMessage(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="auth-card">
      <p className="eyebrow">Account recovery</p>
      <h2>Set a new password</h2>
      <p className="auth-card__intro">Choose a strong new password for your account.</p>
      {message && <ErrorMessage title="Reset failed">{message}</ErrorMessage>}
      <form className="auth-form" onSubmit={handleSubmit} noValidate>
        <Input
          id="reset-token"
          label="Reset token"
          type="text"
          placeholder="Paste reset token"
          value={token}
          error={errors.token}
          onChange={(event) => setToken(event.target.value)}
        />
        <Input
          id="reset-password"
          label="New password"
          type="password"
          autoComplete="new-password"
          placeholder="At least 8 characters"
          maxLength={128}
          value={newPassword}
          error={errors.newPassword}
          onChange={(event) => setNewPassword(event.target.value)}
        />
        <Input
          id="reset-confirm"
          label="Confirm new password"
          type="password"
          autoComplete="new-password"
          placeholder="Re-enter your new password"
          value={confirmPassword}
          error={errors.confirmPassword}
          onChange={(event) => setConfirmPassword(event.target.value)}
        />
        <Button type="submit" className="auth-submit" disabled={busy}>
          {busy ? 'Resetting…' : 'Reset password'}
        </Button>
      </form>
      <p className="auth-switch">
        <Link to="/login">Back to sign in</Link>
      </p>
    </div>
  )
}

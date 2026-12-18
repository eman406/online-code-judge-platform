const DRAFT_KEY_PREFIX = 'ocjp_code_draft'

function draftKey(userId, problemId, language) {
  if (userId == null || problemId == null || !language) return null
  return `${DRAFT_KEY_PREFIX}:${userId}:${problemId}:${language}`
}

function resolveStorage(storage) {
  if (storage !== undefined) return storage
  try {
    return globalThis.localStorage
  } catch {
    return null
  }
}

export function loadCodeDraft(userId, problemId, language, storage) {
  const key = draftKey(userId, problemId, language)
  const target = resolveStorage(storage)
  if (!key || !target) return null

  try {
    return target.getItem(key)
  } catch {
    return null
  }
}

export function saveCodeDraft(userId, problemId, language, code, storage) {
  const key = draftKey(userId, problemId, language)
  const target = resolveStorage(storage)
  if (!key || !target) return false

  try {
    target.setItem(key, code)
    return true
  } catch {
    return false
  }
}

import assert from 'node:assert/strict'
import test from 'node:test'

import { loadCodeDraft, saveCodeDraft } from '../src/services/draftStorage.js'

function memoryStorage() {
  const values = new Map()
  return {
    getItem(key) { return values.get(key) ?? null },
    setItem(key, value) { values.set(key, String(value)) },
  }
}

test('code drafts save and load per user, problem, and language', () => {
  const storage = memoryStorage()
  assert.equal(saveCodeDraft(7, 74, 'python', 'print(3)', storage), true)
  assert.equal(loadCodeDraft(7, 74, 'python', storage), 'print(3)')
  assert.equal(loadCodeDraft(8, 74, 'python', storage), null)
  assert.equal(loadCodeDraft(7, 74, 'cpp', storage), null)
})

test('draft storage safely handles missing keys and unavailable storage', () => {
  assert.equal(loadCodeDraft(null, 74, 'python', memoryStorage()), null)
  assert.equal(saveCodeDraft(7, 74, '', 'code', memoryStorage()), false)
  const blockedStorage = {
    getItem() { throw new Error('storage blocked') },
    setItem() { throw new Error('storage blocked') },
  }
  assert.equal(loadCodeDraft(7, 74, 'python', blockedStorage), null)
  assert.equal(saveCodeDraft(7, 74, 'python', 'code', blockedStorage), false)
})

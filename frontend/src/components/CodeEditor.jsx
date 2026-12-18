import { useEffect, useState } from 'react'
import CodeMirror from '@uiw/react-codemirror'
import { oneDark } from '@codemirror/theme-one-dark'

const languageLoaders = {
  python: async () => (await import('@codemirror/lang-python')).python(),
  javascript: async () => (await import('@codemirror/lang-javascript')).javascript(),
  cpp: async () => (await import('@codemirror/lang-cpp')).cpp(),
  java: async () => (await import('@codemirror/lang-java')).java(),
}

export default function CodeEditor({ language, code, onChange }) {
  const [extension, setExtension] = useState(null)
  useEffect(() => {
    let active = true
    languageLoaders[language]().then((loaded) => { if (active) setExtension(loaded) })
    return () => { active = false }
  }, [language])
  return <CodeMirror value={code} height="390px" theme={oneDark} extensions={extension ? [extension] : []} onChange={onChange} basicSetup={{ lineNumbers: true, foldGutter: true, autocompletion: false }} aria-label="Source code" />
}

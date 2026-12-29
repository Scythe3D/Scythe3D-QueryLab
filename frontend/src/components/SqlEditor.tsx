import CodeMirror from '@uiw/react-codemirror'
import { sql, SQLite } from '@codemirror/lang-sql'
import { autocompletion, type Completion, type CompletionContext } from '@codemirror/autocomplete'
import { EditorView } from '@codemirror/view'
import { oneDark } from '@codemirror/theme-one-dark'
import { useMemo, useRef } from 'react'
import { SQL_KEYWORDS } from '../utils/sql'
import type { SchemaResponse } from '../types/api'

interface SqlEditorProps {
  value: string
  onChange: (value: string) => void
  schema?: SchemaResponse | null
  placeholder?: string
  ariaLabel?: string
  onRun?: () => void
  onRunSelection?: (sql: string) => void
  onSave?: () => void
  onEditorReady?: (view: EditorView) => void
}

function completionSource(schema?: SchemaResponse | null) {
  return (context: CompletionContext) => {
    const match = context.matchBefore(/[\w.]*$/)
    if (!match || (match.from === match.to && !context.explicit)) return null
    const typed = match.text.toLowerCase()
    const options: Completion[] = []
    const add = (label: string, type: Completion['type'], detail?: string) => {
      if (!typed || label.toLowerCase().startsWith(typed) || typed.includes('.')) {
        options.push({ label, type, detail, apply: label })
      }
    }
    SQL_KEYWORDS.forEach((keyword) => add(keyword, 'keyword'))
    schema?.tables.forEach((table) => {
      add(table.name, 'class', table.type)
      table.columns.forEach((column) => add(`${table.name}.${column.name}`, 'property', column.type))
    })
    const word = typed.split('.').pop() ?? typed
    const filtered = options.filter((option) => {
      const label = option.label.toLowerCase()
      return !word || label === word || label.endsWith(`.${word}`) || label.startsWith(word)
    })
    return { from: match.from, options: filtered.slice(0, 120), validFor: /^[\w.]*$/ }
  }
}

function toggleSqlComment(view: EditorView) {
  const selection = view.state.selection.main
  const line = view.state.doc.lineAt(selection.head)
  const from = selection.from === selection.to ? line.from : selection.from
  const to = selection.from === selection.to ? line.to : selection.to
  const text = view.state.sliceDoc(from, to)
  const lines = text.split('\n')
  const allCommented = lines.every((lineText) => !lineText.trim() || lineText.trimStart().startsWith('--'))
  const replacement = lines
    .map((lineText) => {
      if (!lineText.trim()) return lineText
      if (allCommented) return lineText.replace(/^\s*--\s?/, '')
      return `-- ${lineText}`
    })
    .join('\n')
  view.dispatch({ changes: { from, to, insert: replacement } })
}

export default function SqlEditor({ value, onChange, schema, placeholder, ariaLabel, onRun, onRunSelection, onSave, onEditorReady }: SqlEditorProps) {
  const viewRef = useRef<EditorView | null>(null)
  const extensions = useMemo(
    () => [
      sql({ dialect: SQLite }),
      autocompletion({ override: [completionSource(schema)], activateOnTyping: true }),
      EditorView.lineWrapping,
    ],
    [schema],
  )

  return (
    <div
      className="editor-wrap"
      onKeyDown={(event) => {
        if (!(event.ctrlKey || event.metaKey)) return
        if (event.key === 'Enter') {
          event.preventDefault()
          const view = viewRef.current
          const selection = view?.state.selection.main
          const selected = selection && selection.from !== selection.to ? view.state.sliceDoc(selection.from, selection.to).trim() : ''
          if (selected && onRunSelection) onRunSelection(selected)
          else onRun?.()
        } else if (event.key.toLowerCase() === 's' && onSave) {
          event.preventDefault()
          onSave()
        } else if (event.key === '/') {
          event.preventDefault()
          if (viewRef.current) toggleSqlComment(viewRef.current)
        }
      }}
    >
      <CodeMirror
        value={value}
        height="100%"
        theme={oneDark}
        extensions={extensions}
        onChange={onChange}
        onCreateEditor={(view) => {
          viewRef.current = view
          onEditorReady?.(view)
        }}
        placeholder={placeholder}
        aria-label={ariaLabel || 'SQL editor'}
        basicSetup={{
          lineNumbers: true,
          foldGutter: true,
          highlightActiveLine: true,
          highlightActiveLineGutter: true,
          autocompletion: true,
          closeBrackets: true,
          bracketMatching: true,
          indentOnInput: true,
          searchKeymap: true,
          history: true,
        }}
      />
    </div>
  )
}

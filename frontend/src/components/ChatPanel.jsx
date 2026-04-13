import { useState } from 'react'

function ChatPanel({ onAsk, messages, error, loading }) {
  const [text, setText] = useState('')

  const submit = (e) => {
    e.preventDefault()
    if (!text.trim()) return
    onAsk(text.trim())
    setText('')
  }

  return (
    <div style={{ marginBottom: 24 }}>
      <form onSubmit={submit} style={{ display: 'flex', gap: 8 }}>
        <input
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Ask a question (e.g. top 5 invoices by amount)"
          style={{ flex: 1, padding: 10 }}
          disabled={loading}
        />
        <button type="submit" style={{ padding: '10px 16px' }} disabled={loading}>
          {loading ? 'Loading...' : 'Ask'}
        </button>
      </form>
      {loading && <div style={{ marginTop: 8 }}>Query in progress, please wait...</div>}

      {error && <div style={{ color: 'red', marginTop: 8 }}>{error}</div>}

      <div style={{ marginTop: 18 }}>
        {messages.map((msg) => (
          <div key={msg.id} style={{ marginBottom: 10 }}>
            <strong>{msg.role === 'user' ? 'You' : 'Assistant'}:</strong> {msg.text}
          </div>
        ))}
      </div>
    </div>
  )
}

export default ChatPanel

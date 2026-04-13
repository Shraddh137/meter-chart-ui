import { useState } from 'react'
import ChatPanel from './components/ChatPanel'
import GraphRenderer from './components/GraphRenderer'
import { askQuestion } from './services/api'

function App() {
  const [messages, setMessages] = useState([])
  const [apiError, setApiError] = useState(null)
  const [isLoading, setIsLoading] = useState(false)

  const onAsk = async (question) => {
    setIsLoading(true)
    const userEntry = { id: Date.now(), role: 'user', text: question }
    setMessages((prev) => [...prev, userEntry])

    try {
      const response = await askQuestion(question)
      if (!response.success) {
        throw new Error(response.query_response?.error || 'Unknown API error')
      }

      const assistant = {
        id: Date.now() + 1,
        role: 'assistant',
        text: `SQL: ${response.query_response.query} | rows: ${response.query_response.row_count}`,
        graphSpec: response.graph_spec,
      }
      setMessages((prev) => [...prev, assistant])
      setApiError(null)
    } catch (err) {
      setApiError(err.message)
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <div style={{ maxWidth: 980, margin: 'auto', padding: 20, fontFamily: 'Arial, sans-serif' }}>
      <h1>Meter Readings Chat + Graph</h1>
      <ChatPanel onAsk={onAsk} messages={messages} error={apiError} loading={isLoading} />
      {messages.map((msg) =>
        msg.graphSpec ? (
          <div key={msg.id} style={{ marginBottom: 32, paddingBottom: 16, borderBottom: '1px solid #eee' }}>
            <GraphRenderer graphSpec={msg.graphSpec} />
          </div>
        ) : null
      )}
    </div>
  )
}

export default App

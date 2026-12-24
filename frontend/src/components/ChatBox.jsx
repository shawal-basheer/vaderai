import { useEffect, useRef, useState } from 'react'
import axios from 'axios'
import { ArrowUp, Square, Volume2 } from 'lucide-react'
import API_URL from '../config'

const HINTS = ['Weather in Tokyo', 'Compare Dubai and Delhi', 'Climate change in London', 'Best time to visit Rome']
const HISTORY_LENGTH = 8 // earlier messages sent along, so the AI understands "yes" or "and Oslo?"
const canSpeak = 'speechSynthesis' in window

// Understands "past 30 years", "20 years ago" and "since 1990". Otherwise 1970.
const extractStartYear = (text) => {
  const since = text.match(/\b(?:since|from)\s+(\d{4})\b/i)
  if (since) return Number(since[1])
  const years = text.match(/\b(\d{1,3})\s*years?\b/i)
  if (years) return new Date().getFullYear() - Number(years[1])
  return 1970
}

function ChatBox({ onWeather, onCompare, onTravel, onClimate }) {
  const [messages, setMessages] = useState([
    { role: 'ai', text: 'Hi! Ask me about the weather, climate history or the best time to travel, anywhere in the world.' },
  ])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [slow, setSlow] = useState(false)
  const [speaking, setSpeaking] = useState(null) // index of the message being read aloud
  const listRef = useRef(null)

  // Scroll the message list only, not the whole page.
  useEffect(() => {
    listRef.current.scrollTo({ top: listRef.current.scrollHeight, behavior: 'smooth' })
  }, [messages, loading, slow])

  // The free server sleeps when unused, so explain a long wait.
  useEffect(() => {
    if (!loading) return
    const timer = setTimeout(() => setSlow(true), 6000)
    return () => {
      clearTimeout(timer)
      setSlow(false)
    }
  }, [loading])

  // Stop talking if the chat is closed.
  useEffect(() => () => { if (canSpeak) window.speechSynthesis.cancel() }, [])

  // extra holds the action and data of an AI answer. They are sent back as history.
  const addMessage = (role, text, extra) => setMessages((previous) => [...previous, { role, text, ...extra }])

  const showResult = (action, data, question) => {
    if (action === 'show_weather') onWeather(data)
    if (action === 'show_compare') onCompare(...data.split(','))
    if (action === 'show_travel') onTravel(data)
    if (action === 'show_climate') onClimate(data, extractStartYear(question))
  }

  const ask = async (text) => {
    const question = text.trim()
    if (!question || loading) return
    const history = messages.slice(-HISTORY_LENGTH)
    setInput('')
    addMessage('user', question)
    setLoading(true)
    try {
      const { data } = await axios.post(`${API_URL}/chat`, { message: question, history })
      addMessage('ai', data.response, { action: data.action, data: data.data })
      showResult(data.action, data.data, question)
    } catch (error) {
      const detail = error.response?.data?.detail
      addMessage('ai', `Sorry, I could not answer that. ${typeof detail === 'string' ? detail : 'Please try again.'}`)
    } finally {
      setLoading(false)
    }
  }

  const speak = (text, index) => {
    window.speechSynthesis.cancel()
    if (speaking === index) {
      setSpeaking(null)
      return
    }
    // Leave out emojis and formatting signs, they sound strange when read aloud.
    const cleanText = text.replace(/\p{Extended_Pictographic}|\uFE0F|[*#]/gu, '').trim()
    const utterance = new SpeechSynthesisUtterance(cleanText)
    utterance.lang = 'en-GB'
    utterance.rate = 0.9
    // Only clear our own message: another one may have started in the meantime.
    const finish = () => setSpeaking((current) => (current === index ? null : current))
    utterance.onend = finish
    utterance.onerror = finish
    setSpeaking(index)
    window.speechSynthesis.speak(utterance)
  }

  return (
    <section aria-label="Chat" className="card flex h-full flex-col overflow-hidden">
      <h2 className="border-b border-line px-4 py-3 text-sm font-bold">Ask VäderAI</h2>

      <div ref={listRef} role="log" className="flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto p-4">
        {messages.map((message, i) => (message.role === 'user' ? (
          <p key={i} className="max-w-[85%] self-end whitespace-pre-line break-words rounded-3xl rounded-br-lg bg-blue-700 px-4 py-2.5 text-sm leading-relaxed text-white">
            {message.text}
          </p>
        ) : (
          <div key={i} className="flex max-w-[92%] flex-col items-start gap-1 self-start">
            <p className="whitespace-pre-line break-words rounded-3xl rounded-bl-lg bg-soft px-4 py-2.5 text-sm leading-relaxed">
              {message.text}
            </p>
            {canSpeak && (
              <button
                type="button"
                onClick={() => speak(message.text, i)}
                className="flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-semibold text-muted hover:text-ink"
              >
                {speaking === i ? <><Square size={13} aria-hidden="true" /> Stop</> : <><Volume2 size={14} aria-hidden="true" /> Listen</>}
              </button>
            )}
          </div>
        )))}

        {loading && (
          <p role="status" className="animate-pulse self-start rounded-3xl rounded-bl-lg bg-soft px-4 py-2.5 text-sm text-muted">
            {slow ? 'Waking up the server. This can take about a minute.' : 'Thinking...'}
          </p>
        )}

        {messages.length === 1 && !loading && (
          <div className="mt-auto flex flex-col gap-1.5">
            {HINTS.map((hint) => (
              <button
                key={hint}
                type="button"
                onClick={() => ask(hint)}
                className="rounded-full border border-line px-4 py-2 text-left text-xs font-semibold hover:border-accent hover:text-accent"
              >
                {hint}
              </button>
            ))}
          </div>
        )}
      </div>

      <form onSubmit={(event) => { event.preventDefault(); ask(input) }} className="flex gap-2 border-t border-line p-2.5">
        <input
          type="text"
          value={input}
          onChange={(event) => setInput(event.target.value)}
          maxLength={1000}
          aria-label="Your question about weather"
          placeholder="Ask about any place"
          className="h-10 min-w-0 flex-1 rounded-full bg-soft px-4 text-base placeholder:text-muted sm:text-sm"
        />
        <button
          type="submit"
          disabled={loading || !input.trim()}
          aria-label="Send"
          className="grid size-10 shrink-0 place-items-center rounded-full bg-blue-700 text-white hover:bg-blue-800 disabled:opacity-50"
        >
          <ArrowUp size={20} />
        </button>
      </form>
    </section>
  )
}

export default ChatBox

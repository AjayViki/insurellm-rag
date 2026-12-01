'use client';

import { useEffect, useRef, useState, type FormEvent } from 'react';
import ReactMarkdown from 'react-markdown';
import { sendChat, type Message, type Source } from '../lib/api';

export default function Chat() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [sources, setSources] = useState<Source[]>([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, loading]);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    const text = input.trim();
    if (!text || loading) return;

    const history = messages; // everything before this question
    setMessages([...history, { role: 'user', content: text }]);
    setInput('');
    setLoading(true);
    setError(null);

    try {
      const res = await sendChat(text, history);
      setMessages((prev) => [...prev, { role: 'assistant', content: res.answer }]);
      setSources(res.sources);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className='mx-auto grid h-screen max-w-7xl grid-cols-1 gap-4 p-4 text-gray-900 lg:grid-cols-2'>
      <section className='flex min-h-0 flex-col rounded-xl border bg-white shadow-sm'>
        <header className='border-b p-4'>
          <h1 className='text-xl font-semibold'>🏢 Insurellm Expert Assistant</h1>
          <p className='text-sm text-gray-500'>Ask me anything about Insurellm!</p>
        </header>

        <div className='flex-1 space-y-3 overflow-y-auto p-4'>
          {messages.map((m, i) => (
            <div key={i} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
              <div
                className={`max-w-[85%] rounded-2xl px-4 py-2 text-sm ${
                  m.role === 'user' ? 'bg-orange-500 text-white' : 'bg-gray-100'
                }`}
              >
                <ReactMarkdown>{m.content}</ReactMarkdown>
              </div>
            </div>
          ))}
          {loading && <p className='text-sm text-gray-400'>Thinking…</p>}
          {error && <p className='text-sm text-red-600'>{error}</p>}
          <div ref={bottomRef} />
        </div>

        <form onSubmit={handleSubmit} className='flex gap-2 border-t p-4'>
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder='Ask anything about Insurellm...'
            className='flex-1 rounded-lg border px-3 py-2 text-sm outline-none focus:border-orange-500'
          />
          <button
            type='submit'
            disabled={loading || !input.trim()}
            className='rounded-lg bg-orange-500 px-4 py-2 text-sm font-medium text-white disabled:opacity-50'
          >
            Send
          </button>
        </form>
      </section>

      <aside className='min-h-0 overflow-y-auto rounded-xl border bg-white p-4 shadow-sm'>
        <h2 className='mb-3 text-lg font-semibold text-orange-500'>Relevant Context</h2>
        {sources.length === 0 ? (
          <p className='text-sm text-gray-400'>Retrieved context will appear here</p>
        ) : (
          sources.map((s, i) => (
            <div key={i} className='mb-4 border-b pb-3 text-sm'>
              <p className='mb-1 font-medium text-orange-500'>Source: {s.source}</p>
              <ReactMarkdown>{s.content}</ReactMarkdown>
            </div>
          ))
        )}
      </aside>
    </div>
  );
}
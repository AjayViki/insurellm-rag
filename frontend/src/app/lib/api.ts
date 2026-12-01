const API_URL = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000';

export type Role = 'user' | 'assistant';
export interface Message { role: Role; content: string; }
export interface Source { source: string; type: string; content: string; }
export interface ChatResponse { answer: string; sources: Source[]; }

export async function sendChat(message: string, history: Message[]): Promise<ChatResponse> {
  const res = await fetch(`${API_URL}/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message, history }),
  });
  if (!res.ok) {
    throw new Error(`API error ${res.status}: ${await res.text()}`);
  }
  return res.json();
}
import type { SessionInfo, Message, Attachment, StreamEvent, TokenStats, ToolInfo } from '../types';

const API_BASE = '/api';

// ============================================================
// Session API
// ============================================================

export async function createSession(): Promise<{ id: string; title: string; created_at: string }> {
  const res = await fetch(`${API_BASE}/sessions`, { method: 'POST' });
  if (!res.ok) throw new Error(`Failed to create session: ${res.status}`);
  return res.json();
}

export async function listSessions(): Promise<SessionInfo[]> {
  const res = await fetch(`${API_BASE}/sessions`);
  if (!res.ok) throw new Error(`Failed to list sessions: ${res.status}`);
  return res.json();
}

export async function getSession(sessionId: string): Promise<{
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  messages: Message[];
  token_usage: TokenStats;
}> {
  const res = await fetch(`${API_BASE}/sessions/${sessionId}`);
  if (!res.ok) throw new Error(`Failed to get session: ${res.status}`);
  return res.json();
}

export async function deleteSession(sessionId: string): Promise<void> {
  const res = await fetch(`${API_BASE}/sessions/${sessionId}`, { method: 'DELETE' });
  if (!res.ok) throw new Error(`Failed to delete session: ${res.status}`);
}

// ============================================================
// Chat API (SSE Streaming)
// ============================================================

export function chatStream(
  sessionId: string,
  message: string,
  attachments: Attachment[],
  onEvent: (event: StreamEvent) => void,
  onDone: (stats: TokenStats) => void,
  onError: (error: string) => void,
  options?: { max_iterations?: number; temperature?: number; max_tokens?: number }
): AbortController {
  const controller = new AbortController();

  const body = JSON.stringify({ message, attachments, options });

  fetch(`${API_BASE}/sessions/${sessionId}/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body,
    signal: controller.signal,
  })
    .then(async (response) => {
      if (!response.ok) {
        onError(`HTTP ${response.status}: ${response.statusText}`);
        return;
      }

      const reader = response.body?.getReader();
      if (!reader) {
        onError('No response body');
        return;
      }

      const decoder = new TextDecoder();
      let buffer = '';

      // SSE state machine: accumulate event fields, dispatch on blank line
      let currentEventType = '';
      let currentEventData = '';

      function dispatchEvent() {
        if (!currentEventType || !currentEventData) return;
        try {
          const data = JSON.parse(currentEventData);
          const event: StreamEvent = { type: currentEventType as StreamEvent['type'], data };
          console.log('[SSE] event:', currentEventType, data);
          onEvent(event);
          if (currentEventType === 'done') {
            onDone(data as TokenStats);
          }
        } catch (e) {
          console.error('Failed to parse SSE data:', e, currentEventData);
        }
        currentEventType = '';
        currentEventData = '';
      }

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop() || '';

        for (const rawLine of lines) {
          const line = rawLine.trim();
          if (!line) {
            // Blank line: dispatch the accumulated event
            dispatchEvent();
            continue;
          }
          if (line.startsWith('event:')) {
            currentEventType = line.slice(6).trim();
          } else if (line.startsWith('data:')) {
            currentEventData = line.slice(5).trim();
          }
          // Ignore other SSE fields like 'id:'
        }
      }

      // Handle any remaining data in buffer
      if (currentEventType || currentEventData) {
        dispatchEvent();
      }
    })
    .catch((err) => {
      if (err.name !== 'AbortError') {
        onError(err.message);
      }
    });

  return controller;
}

// ============================================================
// Tools API
// ============================================================

export async function listTools(): Promise<ToolInfo[]> {
  const res = await fetch(`${API_BASE}/tools`);
  if (!res.ok) throw new Error(`Failed to list tools: ${res.status}`);
  return res.json();
}

export async function testTool(toolName: string, args: Record<string, unknown>): Promise<{ tool: string; result: string }> {
  const res = await fetch(`${API_BASE}/tools/${toolName}/test`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ arguments: args }),
  });
  if (!res.ok) throw new Error(`Failed to test tool: ${res.status}`);
  return res.json();
}

// ============================================================
// File upload helpers
// ============================================================

export function readFileAsBase64(file: File): Promise<{ data: string; mime: string; name: string }> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const result = reader.result as string;
      const [, base64] = result.split(',');
      resolve({
        data: base64,
        mime: file.type || 'application/octet-stream',
        name: file.name,
      });
    };
    reader.onerror = reject;
    reader.readAsDataURL(file);
  });
}

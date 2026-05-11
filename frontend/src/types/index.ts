export interface SessionInfo {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  message_count: number;
}

export interface Message {
  role: 'user' | 'assistant' | 'tool' | 'system';
  content: string | Array<{ type: string; text?: string; image_url?: { url: string } }>;
  tool_calls?: ToolCall[];
  tool_call_id?: string;
}

export interface ToolCall {
  id: string;
  type: 'function';
  function: { name: string; arguments: string };
}

export interface Attachment {
  type: string;
  data: string;
  mime: string;
  name: string;
}

export interface StreamEvent {
  type: 'thought' | 'tool_call' | 'tool_result' | 'final' | 'done' | 'error';
  data: Record<string, unknown>;
}

export interface ThoughtStep {
  id: string;
  step: number;
  type: 'reasoning' | 'tool_call' | 'tool_result';
  label: string;
  content?: string;
  tool?: string;
  params?: unknown;
  result?: string;
  expanded: boolean;
}

export interface TokenStats {
  prompt: number;
  completion: number;
  total: number;
}

export interface ToolInfo {
  name: string;
  description: string;
  parameters: Record<string, unknown>;
}

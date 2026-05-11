import { useState, useRef, useEffect } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import type { Message, TokenStats, Attachment } from '../types';

interface ChatAreaProps {
  messages: Message[];
  finalContent: string;
  isStreaming: boolean;
  tokenStats: TokenStats;
  onSendMessage: (message: string, attachments: Attachment[]) => void;
  hasActiveSession: boolean;
}

function extractText(content: string | unknown[]): string {
  if (typeof content === 'string') return content;
  if (Array.isArray(content)) {
    return content
      .filter((p) => typeof p === 'object' && p !== null && 'type' in p && (p as any).type === 'text')
      .map((p) => (p as any).text || '')
      .join('');
  }
  return '';
}

function hasImage(content: string | unknown[]): { data: string; mime: string } | null {
  if (Array.isArray(content)) {
    for (const part of content) {
      if (typeof part === 'object' && part !== null && 'type' in part && (part as any).type === 'image_url') {
        const url = (part as any).image_url?.url || '';
        if (url.startsWith('data:')) {
          const [, mime, data] = url.match(/^data:([^;]+);base64,(.+)$/)?.groups || {};
          if (mime && data) return { data, mime };
        }
      }
    }
  }
  return null;
}

export default function ChatArea({
  messages,
  finalContent,
  isStreaming,
  tokenStats,
  onSendMessage,
  hasActiveSession,
}: ChatAreaProps) {
  const [inputValue, setInputValue] = useState('');
  const [attachments, setAttachments] = useState<Array<{ file: File; preview: string; data: string; mime: string }>>([]);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, finalContent]);

  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
      textareaRef.current.style.height = Math.min(textareaRef.current.scrollHeight, 120) + 'px';
    }
  }, [inputValue]);

  const handleSend = () => {
    const text = inputValue.trim();
    if (!text && attachments.length === 0) return;
    if (!hasActiveSession) return;

    const atts: Attachment[] = attachments.map((a) => ({
      type: 'image',
      data: a.data,
      mime: a.mime,
      name: a.file.name,
    }));

    onSendMessage(text || '(图片)', atts);
    setInputValue('');
    setAttachments([]);
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const handleFileSelect = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files;
    if (!files) return;

    for (const file of Array.from(files)) {
      const reader = new FileReader();
      reader.onload = () => {
        const result = reader.result as string;
        const [, base64] = result.split(',');
        setAttachments((prev) => [
          ...prev,
          { file, preview: result, data: base64, mime: file.type || 'application/octet-stream' },
        ]);
      };
      reader.readAsDataURL(file);
    }
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const removeAttachment = (index: number) => {
    setAttachments((prev) => prev.filter((_, i) => i !== index));
  };

  const clearAttachments = () => setAttachments([]);

  return (
    <div className="main-area">
      <div className="chat-messages">
        {messages.map((msg, idx) => {
          const text = extractText(msg.content);
          const image = hasImage(msg.content);

          if (msg.role === 'user') {
            return (
              <div key={idx} className="message user">
                <div className="message-avatar">你</div>
                <div className="message-content">
                  {image && <img src={`data:${image.mime};base64,${image.data}`} alt={text} />}
                  <div className="message-bubble">{text}</div>
                </div>
              </div>
            );
          }

          if (msg.role === 'assistant') {
            return (
              <div key={idx} className="message ai">
                <div className="message-avatar">助</div>
                <div className="message-content">
                  <div className="token-stats">
                    消耗输入token:{tokenStats.prompt} 消耗输出token:{tokenStats.completion}
                  </div>
                  <div className="message-bubble">
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>{msg.content as string}</ReactMarkdown>
                  </div>
                </div>
              </div>
            );
          }

          return null;
        })}

        {/* Streaming final content */}
        {isStreaming && finalContent && (
          <div className="message ai">
            <div className="message-avatar">助</div>
            <div className="message-content">
              <div className="token-stats">生成中...</div>
              <div className="message-bubble">
                <ReactMarkdown remarkPlugins={[remarkGfm]}>{finalContent}</ReactMarkdown>
              </div>
            </div>
          </div>
        )}

        {/* Typing indicator */}
        {isStreaming && !finalContent && (
          <div className="message ai">
            <div className="message-avatar">助</div>
            <div className="message-content">
              <div className="message-bubble">
                <div className="typing-indicator">
                  <span></span><span></span><span></span>
                </div>
              </div>
            </div>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      <div className="chat-input-area">
        {attachments.length > 0 && (
          <div className="attachments-preview">
            {attachments.map((a, i) => (
              <div key={i} className="attachment-thumb">
                <img src={a.preview} alt={a.file.name} />
                <button className="remove-att" onClick={() => removeAttachment(i)}>×</button>
              </div>
            ))}
          </div>
        )}
        <div className="input-row">
          <button className="btn-add-file" onClick={() => fileInputRef.current?.click()}>
            添加文件
          </button>
          <input
            ref={fileInputRef}
            type="file"
            accept="image/*"
            multiple
            style={{ display: 'none' }}
            onChange={handleFileSelect}
          />
          <button className="btn-clear-files" onClick={clearAttachments} disabled={attachments.length === 0}>
            清空文件
          </button>
          <textarea
            ref={textareaRef}
            value={inputValue}
            onChange={(e) => setInputValue(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={hasActiveSession ? '请输入内容' : '请先创建或选择会话'}
            disabled={!hasActiveSession || isStreaming}
            rows={1}
          />
          <button className="btn-send" onClick={handleSend} disabled={!hasActiveSession || isStreaming || (!inputValue.trim() && attachments.length === 0)}>
            发送
          </button>
        </div>
      </div>
    </div>
  );
}

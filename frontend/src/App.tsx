import { useState, useEffect, useCallback, useRef } from 'react';
import Sidebar from './components/Sidebar';
import ChatArea from './components/ChatArea';
import ThoughtPanel from './components/ThoughtPanel';
import { createSession, listSessions, getSession } from './services/api';
import type { SessionInfo, Message, TokenStats, ThoughtStep, Attachment } from './types';

interface AgentParams {
  max_iterations?: number;
  temperature?: number;
  max_tokens?: number;
}

function App() {
  const [sessions, setSessions] = useState<SessionInfo[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [tokenStats, setTokenStats] = useState<TokenStats>({ prompt: 0, completion: 0, total: 0 });
  const [thoughtSteps, setThoughtSteps] = useState<ThoughtStep[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [finalContent, setFinalContent] = useState('');

  // Use a ref to track the latest finalContent for the onDone callback
  const finalContentRef = useRef('');
  const [agentParams, setAgentParams] = useState<AgentParams>({});

  // Load sessions on mount
  useEffect(() => {
    loadSessions();
  }, []);

  async function loadSessions() {
    try {
      const list = await listSessions();
      setSessions(list);
    } catch (e) {
      console.error('Failed to load sessions:', e);
    }
  }

  async function handleNewSession() {
    try {
      const session = await createSession();
      await loadSessions();
      setActiveSessionId(session.id);
      setMessages([]);
      setThoughtSteps([]);
      setTokenStats({ prompt: 0, completion: 0, total: 0 });
      setFinalContent('');
      finalContentRef.current = '';
    } catch (e) {
      console.error('Failed to create session:', e);
    }
  }

  async function handleSelectSession(sessionId: string) {
    try {
      const detail = await getSession(sessionId);
      setActiveSessionId(sessionId);
      setMessages(detail.messages);
      setTokenStats(detail.token_usage);
      setThoughtSteps([]);
      setFinalContent('');
      finalContentRef.current = '';
    } catch (e) {
      console.error('Failed to load session:', e);
    }
  }

  async function handleDeleteSession(sessionId: string) {
    try {
      const { deleteSession } = await import('./services/api');
      await deleteSession(sessionId);
      await loadSessions();
      if (activeSessionId === sessionId) {
        setActiveSessionId(null);
        setMessages([]);
        setThoughtSteps([]);
        setTokenStats({ prompt: 0, completion: 0, total: 0 });
        setFinalContent('');
        finalContentRef.current = '';
      }
    } catch (e) {
      console.error('Failed to delete session:', e);
    }
  }

  const handleSendMessage = useCallback((message: string, attachments: Attachment[]) => {
    if (!activeSessionId) return;

    setIsStreaming(true);
    setElapsedSeconds(0);
    setFinalContent('');
    finalContentRef.current = '';
    setThoughtSteps([]);

    const userMsg: Message = {
      role: 'user',
      content: message,
    };
    setMessages((prev) => [...prev, userMsg]);

    const paramsToSend = Object.keys(agentParams).length > 0 ? agentParams : undefined;

    const timer = setInterval(() => {
      setElapsedSeconds((s) => s + 1);
    }, 1000);

    import('./services/api').then(({ chatStream }) => {
      chatStream(
        activeSessionId,
        message,
        attachments,
        (event) => {
          if (event.type === 'thought') {
            setThoughtSteps((prev) => [
              ...prev,
              {
                id: `step-${event.data.step}`,
                step: event.data.step as number,
                type: 'reasoning',
                label: `研究完成：第${event.data.step}轮工具决策`,
                content: event.data.content as string,
                expanded: false,
              },
            ]);
          } else if (event.type === 'tool_call') {
            setThoughtSteps((prev) => [
              ...prev,
              {
                id: `tool-${event.data.tool}-${Date.now()}`,
                step: event.data.step as number,
                type: 'tool_call',
                label: `工具调用：${event.data.tool}`,
                tool: event.data.tool as string,
                params: event.data.params,
                expanded: false,
              },
            ]);
          } else if (event.type === 'tool_result') {
            setThoughtSteps((prev) => {
              const updated = [...prev];
              const lastToolStep = [...updated].reverse().find((s) => s.type === 'tool_call' && s.tool === event.data.tool);
              if (lastToolStep) {
                lastToolStep.result = event.data.result as string;
              }
              return updated;
            });
          } else if (event.type === 'final') {
            const chunk = event.data.content as string;
            setFinalContent((prev) => {
              const next = prev + chunk;
              finalContentRef.current = next;
              return next;
            });
          } else if (event.type === 'error') {
            clearInterval(timer);
            setIsStreaming(false);
          }
        },
        (stats) => {
          clearInterval(timer);
          setIsStreaming(false);
          setTokenStats(stats);
          // Use the ref value instead of the stale closure capture
          setMessages((prev) => [...prev, { role: 'assistant', content: finalContentRef.current }]);
          setFinalContent('');
          finalContentRef.current = '';
          loadSessions();
        },
        (error) => {
          clearInterval(timer);
          setIsStreaming(false);
          console.error('Stream error:', error);
        },
        paramsToSend
      );
    });
  }, [activeSessionId, agentParams]);

  return (
    <div className="layout">
      <Sidebar
        sessions={sessions}
        activeSessionId={activeSessionId}
        onNewSession={handleNewSession}
        onSelectSession={handleSelectSession}
        onDeleteSession={handleDeleteSession}
        onRefresh={loadSessions}
        onParamsChange={setAgentParams}
      />
      <ChatArea
        messages={messages}
        finalContent={finalContent}
        isStreaming={isStreaming}
        tokenStats={tokenStats}
        onSendMessage={handleSendMessage}
        hasActiveSession={!!activeSessionId}
      />
      <ThoughtPanel
        steps={thoughtSteps}
        isStreaming={isStreaming}
        elapsedSeconds={elapsedSeconds}
        onToggleStep={(id) => {
          setThoughtSteps((prev) =>
            prev.map((s) => (s.id === id ? { ...s, expanded: !s.expanded } : s))
          );
        }}
      />
    </div>
  );
}

export default App;

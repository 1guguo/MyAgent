import { useState } from 'react';
import type { SessionInfo } from '../types';

interface AgentParams {
  max_iterations: number;
  temperature: number;
  max_tokens: number;
}

const DEFAULT_PARAMS: AgentParams = {
  max_iterations: 10,
  temperature: 0.7,
  max_tokens: 4096,
};

interface SidebarProps {
  sessions: SessionInfo[];
  activeSessionId: string | null;
  onNewSession: () => void;
  onSelectSession: (id: string) => void;
  onDeleteSession: (id: string) => void;
  onRefresh: () => void;
  onParamsChange?: (params: AgentParams) => void;
}

function formatTime(iso: string): string {
  const d = new Date(iso);
  const now = new Date();
  const diff = now.getTime() - d.getTime();
  const mins = Math.floor(diff / 60000);
  if (mins < 1) return '刚刚';
  if (mins < 60) return `${mins}分钟前`;
  const hours = Math.floor(mins / 60);
  if (hours < 24) return `${hours}小时前`;
  const days = Math.floor(hours / 24);
  if (days < 7) return `${days}天前`;
  return d.toLocaleDateString('zh-CN');
}

export default function Sidebar({
  sessions,
  activeSessionId,
  onNewSession,
  onSelectSession,
  onDeleteSession,
  onRefresh,
  onParamsChange,
}: SidebarProps) {
  const [showParams, setShowParams] = useState(false);
  const [params, setParams] = useState<AgentParams>(DEFAULT_PARAMS);

  function updateParam(key: keyof AgentParams, value: number) {
    const updated = { ...params, [key]: value };
    setParams(updated);
    onParamsChange?.(updated);
  }

  function handleReset() {
    setParams(DEFAULT_PARAMS);
    onParamsChange?.(DEFAULT_PARAMS);
  }

  return (
    <div className="sidebar">
      <div className="sidebar-header">
        <h2>react — 执行通用 ReAct 工具循环</h2>
        <div className="sidebar-actions">
          <button className="primary" onClick={onNewSession}>+ 新会话</button>
          <button onClick={onRefresh}>刷新</button>
          <button
            className={showParams ? 'active' : ''}
            onClick={() => setShowParams(!showParams)}
            title="可选参数"
          >
            可选参数
          </button>
        </div>
      </div>

      {showParams && (
        <div className="params-panel">
          <div className="params-header">
            <span className="params-title">可选参数</span>
            <button className="params-reset" onClick={handleReset}>重置</button>
          </div>
          <div className="params-body">
            <div className="param-field">
              <label htmlFor="param-max-iterations">最大工具调用次数</label>
              <input
                id="param-max-iterations"
                type="number"
                min={1}
                max={100}
                value={params.max_iterations}
                onChange={(e) => updateParam('max_iterations', parseInt(e.target.value) || 10)}
              />
            </div>
            <div className="param-field">
              <label htmlFor="param-temperature">温度</label>
              <input
                id="param-temperature"
                type="number"
                min={0}
                max={2}
                step={0.1}
                value={params.temperature}
                onChange={(e) => updateParam('temperature', parseFloat(e.target.value) || 0.7)}
              />
            </div>
            <div className="param-field">
              <label htmlFor="param-max-tokens">最大输出 token</label>
              <input
                id="param-max-tokens"
                type="number"
                min={1}
                max={128000}
                value={params.max_tokens}
                onChange={(e) => updateParam('max_tokens', parseInt(e.target.value) || 4096)}
              />
            </div>
          </div>
        </div>
      )}

      <div className="session-list">
        {sessions.length === 0 && (
          <div style={{ padding: '20px', textAlign: 'center', color: '#94a3b8', fontSize: '13px' }}>
            暂无会话，点击"新会话"开始
          </div>
        )}
        {sessions.map((s) => (
          <div
            key={s.id}
            className={`session-item ${s.id === activeSessionId ? 'active' : ''}`}
            onClick={() => onSelectSession(s.id)}
          >
            <div className="title">{s.title}</div>
            <div className="meta">{formatTime(s.updated_at)}</div>
            <button
              className="close-btn"
              onClick={(e) => { e.stopPropagation(); onDeleteSession(s.id); }}
              title="删除会话"
            >
              ×
            </button>
          </div>
        ))}
      </div>
    </div>
  );
}

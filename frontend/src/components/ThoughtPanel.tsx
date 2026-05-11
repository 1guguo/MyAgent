import type { ThoughtStep } from '../types';

interface ThoughtPanelProps {
  steps: ThoughtStep[];
  isStreaming: boolean;
  elapsedSeconds: number;
  onToggleStep: (id: string) => void;
}

function formatElapsed(seconds: number): string {
  const m = Math.floor(seconds / 60);
  const s = seconds % 60;
  if (m === 0) return `${s}秒`;
  return `${m}分${s}秒`;
}

function getStepIcon(step: ThoughtStep): string {
  if (step.type === 'tool_call') return '';
  if (step.type === 'tool_result') return '✅';
  return '💡';
}

export default function ThoughtPanel({ steps, isStreaming, elapsedSeconds, onToggleStep }: ThoughtPanelProps) {
  const completedCount = isStreaming ? steps.length : steps.length;
  const totalCount = isStreaming ? steps.length + 1 : steps.length;
  const progress = totalCount > 0 ? Math.round((completedCount / totalCount) * 100) : 0;

  const handleExport = () => {
    const data = {
      exportedAt: new Date().toISOString(),
      steps: steps.map(s => ({
        type: s.type,
        label: s.label,
        content: s.content,
        params: s.params,
        result: s.result,
      })),
      elapsedSeconds: elapsedSeconds,
    };
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `thought-${Date.now()}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="thought-panel">
      <div className="thought-header">
        <h3>思考</h3>
        <div className="header-actions">
          <button onClick={handleExport} disabled={steps.length === 0} title="导出思考过程">导出</button>
        </div>
        <span className="elapsed">{formatElapsed(elapsedSeconds)}</span>
      </div>
      <div className="thought-progress">
        <div className="progress-bar-bg">
          <div className="progress-bar-fill" style={{ width: `${progress}%` }} />
        </div>
        <div className="progress-text">
          {isStreaming ? '进行中' : '已完成'} {steps.length} 步
        </div>
      </div>
      <div className="thought-steps">
        {steps.length === 0 && !isStreaming && (
          <div style={{ padding: '20px', textAlign: 'center', color: '#94a3b8', fontSize: '13px' }}>
            发送消息后，思考过程将在这里显示
          </div>
        )}
        {steps.map((step) => (
          <div
            key={step.id}
            className={`thought-step ${step.expanded ? 'active' : ''}`}
            onClick={() => onToggleStep(step.id)}
          >
            <div className="step-header">
              <span className="step-icon">{getStepIcon(step)}</span>
              <span className="step-label">{step.label}</span>
              <span className="step-toggle">{step.expanded ? '收起' : '展开'}</span>
            </div>
            {step.expanded && (
              <div className="step-detail">
                {step.content && <div style={{ marginBottom: 6 }}>{String(step.content)}</div>}
                {step.params != null && (
                  <div>
                    <strong>参数：</strong>
                    <pre style={{ margin: '4px 0', fontSize: 11 }}>
                      {typeof step.params === 'string' ? step.params as string : JSON.stringify(step.params, null, 2)}
                    </pre>
                  </div>
                )}
                {step.result != null && step.result !== '' && (
                  <div>
                    <strong>结果：</strong>
                    <pre style={{ margin: '4px 0', fontSize: 11, whiteSpace: 'pre-wrap', wordBreak: 'break-word' }}>
                      {String(step.result)}
                    </pre>
                  </div>
                )}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}

import React, { useState } from 'react';
import {
  Activity,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';
import { Card, CardHeader, CardContent } from './ui/Card';
import { Badge } from './ui/Badge';

const StepItem = ({ step, isLast }) => {
  const [expanded, setExpanded] = useState(false);

  const isCompleted = step.status === 'completed';
  const isFailed = step.status === 'failed';
  const isRunning = step.status === 'running';

  return (
    <div className="relative pl-6 pb-5 last:pb-1 group">
      {/* Vertical Connecting Line */}
      {!isLast && (
        <div className="absolute left-2.5 top-5 bottom-0 w-px bg-[var(--border-subtle)] group-hover:bg-[var(--border-strong)] transition-colors" />
      )}

      {/* Step Marker Dot */}
      <div
        className={`absolute left-0 top-0.5 w-5 h-5 rounded-full flex items-center justify-center text-[10px] font-mono tabular-nums font-bold shrink-0 transition-all ${
          isCompleted
            ? 'status-verified border'
            : isFailed
            ? 'status-failed border'
            : isRunning
            ? 'status-warning border animate-pulse'
            : 'bg-[var(--surface-secondary)] text-[var(--text-secondary)] border border-[var(--border-subtle)]'
        }`}
      >
        {step.step_number}
      </div>

      <div className="surface-card-subtle p-3 space-y-1.5 border border-[var(--border-subtle)] hover:border-[var(--border-strong)] transition-colors">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="font-semibold text-xs text-[var(--text-primary)]">
            {step.title}
          </span>

          <div className="flex items-center gap-2">
            {step.tool_name && (
              <span className="text-[10px] font-mono text-[var(--text-secondary)] bg-[var(--surface-code)] px-2 py-0.5 rounded border border-[var(--border-subtle)]">
                {step.tool_name}
              </span>
            )}
            <Badge
              variant={
                isCompleted
                  ? 'verified'
                  : isFailed
                  ? 'failed'
                  : isRunning
                  ? 'investigating'
                  : 'neutral'
              }
              size="xs"
              showDot
            >
              {step.status}
            </Badge>
          </div>
        </div>

        <p className="text-xs text-[var(--text-secondary)] font-sans leading-relaxed">
          {step.summary}
        </p>

        {step.detail && (
          <div className="pt-1">
            <button
              onClick={() => setExpanded((prev) => !prev)}
              className="text-xs text-[var(--accent-text)] hover:text-[var(--accent-hover)] font-sans font-medium cursor-pointer flex items-center gap-1"
            >
              <span>{expanded ? 'Hide Step Output' : 'View Step Execution Output'}</span>
              {expanded ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
            </button>
            {expanded && (
              <pre className="mt-2 p-2.5 code-editor-panel font-mono text-[11px] text-[var(--text-primary)] whitespace-pre-wrap max-h-48 overflow-y-auto leading-relaxed">
                {step.detail}
              </pre>
            )}
          </div>
        )}
      </div>
    </div>
  );
};

export const AgentTimeline = ({ steps = [], isRunning = false }) => {
  return (
    <Card variant="primary">
      <CardHeader
        title="Autonomous Execution Timeline"
        subtitle={`Chronological trace of agent actions (${steps.length} steps)`}
        icon={Activity}
        badge={
          isRunning ? (
            <Badge variant="investigating" size="xs" showDot>
              Agent Active
            </Badge>
          ) : (
            <Badge variant="neutral" size="xs">
              {steps.length} Steps
            </Badge>
          )
        }
      />

      <CardContent>
        {steps.length === 0 ? (
          <div className="py-8 text-center text-[var(--text-secondary)] text-xs font-sans">
            No agent steps executed yet. Click &ldquo;Start Autonomous Debugging&rdquo; to launch defect analysis.
          </div>
        ) : (
          <div className="space-y-0.5 pt-1">
            {steps.map((step, idx) => (
              <StepItem
                key={step.id || idx}
                step={step}
                isLast={idx === steps.length - 1}
              />
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
};

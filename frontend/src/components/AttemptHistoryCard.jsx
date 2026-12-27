import React, { useState } from 'react';
import {
  RotateCcw,
  ShieldCheck,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';
import { Card, CardHeader, CardContent } from './ui/Card';
import { Badge } from './ui/Badge';

const AttemptItem = ({ attempt, index }) => {
  const [showDiff, setShowDiff] = useState(false);
  const [showFailureOutput, setShowFailureOutput] = useState(false);

  const isSuccess =
    attempt.status === 'VERIFIED' ||
    (attempt.test_status === 'PASSED' && attempt.failed_tests === 0);
  const isValidationFailure = attempt.patch_validation_passed === false;
  const isRolledBack =
    attempt.status === 'ROLLED_BACK' || attempt.status === 'FAILED_FINAL';

  const statusVariant = isSuccess
    ? 'verified'
    : isValidationFailure
    ? 'warning'
    : isRolledBack
    ? 'failed'
    : 'neutral';

  const statusLabel = isSuccess
    ? 'VERIFIED'
    : isValidationFailure
    ? 'AST VALIDATION FAILED'
    : attempt.status || 'FAILED';

  return (
    <div className="surface-card-subtle p-3.5 space-y-3 border border-[var(--border-subtle)] transition-colors hover:border-[var(--border-strong)]">
      {/* Top Bar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-subtle)] pb-2.5">
        <div className="flex items-center gap-2">
          <span className="font-semibold text-xs text-[var(--text-primary)]">
            Attempt #{attempt.attempt_number || index + 1}
          </span>
          {attempt.affected_file && (
            <span className="text-[11px] font-mono text-[var(--text-secondary)]">
              • {attempt.affected_file}{' '}
              {attempt.affected_function ? `(${attempt.affected_function}())` : ''}
            </span>
          )}
        </div>

        <div className="flex items-center gap-2">
          {attempt.model_used && (
            <Badge variant="neutral" size="xs">
              {attempt.model_used}
            </Badge>
          )}
          <Badge variant={statusVariant} size="xs" showDot>
            {statusLabel}
          </Badge>
        </div>
      </div>

      {/* Hypothesis & Reasoning */}
      <div className="space-y-1">
        <div className="text-xs font-medium text-[var(--text-primary)]">
          Hypothesis: <span className="text-[var(--text-secondary)] font-normal">{attempt.hypothesis_title || 'Autonomous Defect Analysis'}</span>
        </div>
        {attempt.hypothesis_description && (
          <p className="text-[11px] text-[var(--text-secondary)] leading-relaxed font-sans">
            {attempt.hypothesis_description}
          </p>
        )}
      </div>

      {/* Self-Correction Diagnosis */}
      {attempt.diagnosis_of_previous && (
        <div className="p-2.5 rounded bg-amber-500/10 border border-amber-500/20 space-y-1">
          <span className="text-[10px] font-sans font-semibold uppercase tracking-wider text-[var(--warning-text)] block">
            Self-Correction Diagnosis of Prior Failure:
          </span>
          <p className="text-xs text-[var(--text-primary)] leading-relaxed font-sans">
            {attempt.diagnosis_of_previous}
          </p>
        </div>
      )}

      {/* Validation & Test Stats Row */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs font-sans">
        <div className="flex items-center justify-between bg-[var(--surface-code)] px-2.5 py-1.5 rounded border border-[var(--border-subtle)]">
          <span className="text-[var(--text-secondary)]">AST Syntax Validation:</span>
          {attempt.patch_validation_passed ? (
            <span className="text-[var(--success-strong)] font-semibold font-mono flex items-center gap-1">
              <ShieldCheck className="w-3 h-3" /> Passed
            </span>
          ) : (
            <span className="text-[var(--error-strong)] font-semibold font-mono">AST Error Flagged</span>
          )}
        </div>

        <div className="flex items-center justify-between bg-[var(--surface-code)] px-2.5 py-1.5 rounded border border-[var(--border-subtle)]">
          <span className="text-[var(--text-secondary)]">Pytest Outcomes:</span>
          <span className="font-mono tabular-nums">
            {attempt.total_tests > 0 ? (
              <span
                className={
                  attempt.failed_tests === 0
                    ? 'text-[var(--success-strong)] font-semibold'
                    : 'text-[var(--error-strong)] font-semibold'
                }
              >
                {attempt.passed_tests} / {attempt.total_tests} Passed
              </span>
            ) : !attempt.patch_validation_passed ? (
              <span className="text-[var(--text-muted)] font-sans">Blocked by AST check</span>
            ) : (
              <span className="text-[var(--error-strong)] font-sans">
                {attempt.test_status || 'Execution error'}
              </span>
            )}
          </span>
        </div>
      </div>

      {/* AST Validation Error Notice */}
      {attempt.patch_validation_error && (
        <div className="p-2 rounded status-failed border text-xs font-mono">
          <span className="font-bold block mb-0.5">AST Validator Flag:</span>
          <p className="whitespace-pre-wrap">{attempt.patch_validation_error}</p>
        </div>
      )}

      {/* Action Toggles for Diff & Logs */}
      <div className="flex flex-wrap items-center gap-4 pt-1 border-t border-[var(--border-subtle)]">
        {attempt.diff_text && (
          <button
            onClick={() => setShowDiff((prev) => !prev)}
            className="text-xs text-[var(--success-strong)] hover:text-[var(--accent-hover)] font-sans font-medium cursor-pointer flex items-center gap-1"
          >
            <span>{showDiff ? 'Hide Patch Diff' : 'View Candidate Patch Diff'}</span>
            {showDiff ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
          </button>
        )}

        {attempt.failure_output && (
          <button
            onClick={() => setShowFailureOutput((prev) => !prev)}
            className="text-[11px] text-[var(--warning-strong)] hover:underline font-sans font-medium cursor-pointer flex items-center gap-1"
          >
            <span>{showFailureOutput ? 'Hide Failure Trace' : 'View Failure Trace'}</span>
            {showFailureOutput ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
          </button>
        )}
      </div>

      {/* Collapsible Unified Diff */}
      {showDiff && attempt.diff_text && (
        <div className="code-editor-panel p-2.5 text-[11px] max-h-48 overflow-y-auto">
          <span className="text-[var(--text-secondary)] text-[10px] uppercase font-sans font-medium tracking-wider block mb-1">
            Generated Candidate Unified Diff
          </span>
          <pre className="text-[var(--text-primary)] font-mono whitespace-pre-wrap leading-relaxed">
            {attempt.diff_text}
          </pre>
        </div>
      )}

      {/* Collapsible Failure Diagnostics */}
      {showFailureOutput && attempt.failure_output && (
        <div className="code-editor-panel p-2.5 text-xs max-h-48 overflow-y-auto" style={{ borderColor: 'var(--error-border)' }}>
          <span className="text-[var(--error-strong)] text-xs font-sans font-medium block mb-1">
            Captured Test / Traceback Failure Log
          </span>
          <pre className="text-[var(--error-text)] font-mono whitespace-pre-wrap leading-relaxed">
            {attempt.failure_output}
          </pre>
        </div>
      )}
    </div>
  );
};

export const AttemptHistoryCard = ({ attempts = [] }) => {
  if (!attempts || attempts.length === 0) {
    return (
      <Card variant="primary">
        <CardHeader
          title="Self-Correction Iterations"
          subtitle="Autonomous multi-attempt repair feedback loop (Max 3 attempts)"
          icon={RotateCcw}
          badge={<Badge variant="idle">0 Iterations</Badge>}
        />
        <CardContent>
          <div className="py-8 text-center text-[var(--text-secondary)] text-xs font-sans">
            No iterative attempts recorded yet. If an applied patch fails pytest, self-correction diagnostics and candidate revisions appear here.
          </div>
        </CardContent>
      </Card>
    );
  }

  const verifiedAttempt = attempts.find((a) => a.status === 'VERIFIED');
  const allFailed = attempts.length >= 3 && !verifiedAttempt;

  return (
    <Card variant="primary">
      <CardHeader
        title="Self-Correction Iteration History"
        subtitle={`Multi-attempt recovery pipeline (${attempts.length} / 3 Attempts)`}
        icon={RotateCcw}
        badge={
          verifiedAttempt ? (
            <Badge variant="verified" size="xs" showDot>
              Resolved On Attempt #{verifiedAttempt.attempt_number}
            </Badge>
          ) : allFailed ? (
            <Badge variant="failed" size="xs" showDot>
              Attempts Exhausted • Rolled Back
            </Badge>
          ) : (
            <Badge variant="investigating" size="xs" showDot>
              Iteration Active
            </Badge>
          )
        }
      />

      <CardContent className="space-y-3">
        {attempts.map((attempt, index) => (
          <AttemptItem
            key={attempt.id || index}
            attempt={attempt}
            index={index}
          />
        ))}
      </CardContent>
    </Card>
  );
};

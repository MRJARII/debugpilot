import React, { useState } from 'react';
import {
  RotateCw,
  Terminal,
  Check,
  Copy,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';
import { Card, CardHeader, CardContent } from './ui/Card';
import { Badge } from './ui/Badge';
import { Button } from './ui/Button';

const parsePytestCases = (stdout = '') => {
  if (!stdout) return [];
  const cases = [];
  const lines = stdout.split(/\r?\n/);
  const lineRegex = /^(.+?::[^\s]+)\s+(PASSED|FAILED|SKIPPED|ERROR)\b/;

  for (const line of lines) {
    const match = line.trim().match(lineRegex);
    if (match) {
      const fullNodeId = match[1];
      const testName = fullNodeId.split('::').pop() || fullNodeId;
      cases.push({
        nodeId: fullNodeId,
        name: testName,
        outcome: match[2],
      });
    }
  }
  return cases;
};

const parseSkippedCount = (run) => {
  if (!run) return 0;
  const stdout = run.stdout || '';
  const skipMatch = stdout.match(/(\d+)\s+skipped/);
  if (skipMatch) return parseInt(skipMatch[1], 10);
  const derived =
    (run.total_tests || 0) - (run.passed_tests || 0) - (run.failed_tests || 0);
  return derived > 0 ? derived : 0;
};

const RunPanel = ({ title, run, emptyText }) => {
  const [showLogs, setShowLogs] = useState(false);
  const [copied, setCopied] = useState(false);

  const cases = run ? parsePytestCases(run.stdout) : [];
  const skipped = parseSkippedCount(run);
  const isError = run?.status === 'ERROR';
  const isPassed = run?.status === 'PASSED' && run?.failed_tests === 0;

  const handleCopyLogs = () => {
    const text = run?.stdout || run?.stderr || '';
    if (!text) return;
    navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="surface-card-subtle p-3.5 space-y-3">
      <div className="flex items-center justify-between gap-2 border-b border-[var(--border-subtle)] pb-2.5">
        <span className="font-semibold text-xs text-[var(--text-primary)] tracking-tight">
          {title}
        </span>
        {run && (
          <Badge
            variant={isPassed ? 'verified' : isError ? 'warning' : 'failed'}
            size="xs"
            showDot
          >
            {run.passed_tests}/{run.total_tests || 0} Passed
          </Badge>
        )}
      </div>

      {!run ? (
        <div className="text-[var(--text-secondary)] text-xs font-sans py-4 text-center">
          {emptyText}
        </div>
      ) : (
        <div className="space-y-3">
          {/* Quick Metrics Bar */}
          <div className="flex flex-wrap gap-1.5 text-xs font-mono tabular-nums">
            <span className="bg-[var(--surface-code)] border border-[var(--border-subtle)] px-2 py-0.5 rounded text-[var(--text-primary)]">
              Total: {run.total_tests || 0}
            </span>
            <span className="bg-emerald-500/10 border border-emerald-500/20 px-2 py-0.5 rounded text-[var(--success-text)]">
              Passed: {run.passed_tests || 0}
            </span>
            <span className="bg-rose-500/10 border border-rose-500/20 px-2 py-0.5 rounded text-[var(--error-text)]">
              Failed: {run.failed_tests || 0}
            </span>
            {skipped > 0 && (
              <span className="bg-amber-500/10 border border-amber-500/20 px-2 py-0.5 rounded text-[var(--warning-text)]">
                Skipped: {skipped}
              </span>
            )}
          </div>

          {/* Granular Test Cases */}
          {cases.length > 0 && (
            <div className="space-y-1">
              {cases.map((c, idx) => {
                const passed = c.outcome === 'PASSED';
                return (
                  <div
                    key={idx}
                    className="flex items-center justify-between bg-[var(--surface-code)] px-2.5 py-1.5 rounded border border-[var(--border-subtle)] text-xs font-mono"
                  >
                    <span className="text-[var(--text-primary)] truncate max-w-xs sm:max-w-md">
                      {c.name}
                    </span>
                    <span
                      className={`text-[10px] font-bold ${
                        passed ? 'text-[var(--success-strong)]' : 'text-[var(--error-strong)]'
                      }`}
                    >
                      {c.outcome}
                    </span>
                  </div>
                );
              })}
            </div>
          )}

          {/* Expandable Execution Logs */}
          <div className="pt-1">
            <div className="flex items-center justify-between">
              <button
                onClick={() => setShowLogs((prev) => !prev)}
                className="text-xs text-[var(--success-strong)] hover:text-[var(--accent-hover)] flex items-center gap-1 cursor-pointer font-sans font-medium"
              >
                <span>{showLogs ? 'Hide Console Output' : 'View Full Console Output'}</span>
                {showLogs ? (
                  <ChevronUp className="w-3.5 h-3.5" />
                ) : (
                  <ChevronDown className="w-3.5 h-3.5" />
                )}
              </button>

              {showLogs && (
                <button
                  onClick={handleCopyLogs}
                  className="text-[11px] text-[var(--text-secondary)] hover:text-white flex items-center gap-1 font-sans font-medium cursor-pointer"
                >
                  {copied ? <Check className="w-3 h-3 text-[var(--success-strong)]" /> : <Copy className="w-3 h-3" />}
                  <span>{copied ? 'Copied' : 'Copy'}</span>
                </button>
              )}
            </div>

            {showLogs && (
              <pre className="mt-2 p-3 code-editor-panel text-[11px] text-[var(--text-primary)] whitespace-pre-wrap max-h-56 overflow-y-auto leading-relaxed">
                {run.stdout || run.stderr || 'No stdout/stderr captured.'}
              </pre>
            )}
          </div>
        </div>
      )}
    </div>
  );
};

export const TestResultCard = ({
  testRuns = [],
  onRunTests,
  isRunning = false,
}) => {
  const beforeRun =
    testRuns.find((r) => r.run_type === 'BEFORE_FIX') || testRuns[0];
  const afterRun =
    [...testRuns]
      .reverse()
      .find(
        (r) =>
          r.run_type === 'AFTER_FIX' || r.run_type?.startsWith('ATTEMPT_')
      ) || (testRuns.length > 1 ? testRuns[testRuns.length - 1] : null);

  return (
    <Card variant="primary">
      <CardHeader
        title="Pytest Verification Suite"
        subtitle="Automated test reproduction and post-patch validation"
        icon={Terminal}
        actions={
          <Button
            variant="secondary"
            size="sm"
            icon={RotateCw}
            loading={isRunning}
            onClick={onRunTests}
          >
            {isRunning ? 'Running Tests...' : 'Re-run Pytest Suite'}
          </Button>
        }
      />

      <CardContent>
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <RunPanel
            title="Baseline Defect Reproduction"
            run={beforeRun}
            emptyText="Baseline test reproduction will execute during initial agent investigation."
          />
          <RunPanel
            title="Post-Patch Verification Suite"
            run={afterRun}
            emptyText="Verification run will execute after candidate patch is applied to the repository."
          />
        </div>
      </CardContent>
    </Card>
  );
};

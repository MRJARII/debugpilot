import React, { useEffect, useState, useCallback } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import {
  Sparkles,
  Play,
  RotateCcw,
  AlertOctagon,
  CheckCircle2,
  AlertTriangle,
} from 'lucide-react';
import { AgentTimeline } from '../components/AgentTimeline';
import { RootCauseCard } from '../components/RootCauseCard';
import { SourceCodeContextCard } from '../components/SourceCodeContextCard';
import { PatchDiffView } from '../components/PatchDiffView';
import { TestResultCard } from '../components/TestResultCard';
import { AttemptHistoryCard } from '../components/AttemptHistoryCard';
import { ErrorBanner } from '../components/ErrorBanner';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { Modal } from '../components/ui/Modal';
import { Tabs } from '../components/ui/Tabs';
import { Skeleton } from '../components/ui/Skeleton';
import {
  getDebugSession,
  getDebugSessions,
  startDebugSession,
  applyPatch,
  runTests,
  resetDebugSession,
  getApiErrorMessage,
} from '../api/client';

export const DebugSession = () => {
  const { sessionId } = useParams();
  const navigate = useNavigate();

  const [sessions, setSessions] = useState([]);
  const [sessionData, setSessionData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [isRunningAgent, setIsRunningAgent] = useState(false);
  const [isApplyingPatch, setIsApplyingPatch] = useState(false);
  const [isRunningTests, setIsRunningTests] = useState(false);
  const [isResetModalOpen, setIsResetModalOpen] = useState(false);
  const [isResetting, setIsResetting] = useState(false);
  const [activeTab, setActiveTab] = useState('all'); // 'all' | 'reasoning' | 'patch' | 'tests'

  const fetchSessionDetails = useCallback(
    async (isBackground = false) => {
      if (!sessionId) return;
      try {
        if (!isBackground) {
          setLoading(true);
          setError('');
        }
        const [detail, allSessions] = await Promise.all([
          getDebugSession(sessionId),
          getDebugSessions(),
        ]);
        setSessionData(detail);
        setSessions(allSessions || []);
      } catch (err) {
        if (!isBackground) {
          setError(
            getApiErrorMessage(
              err,
              `Failed to load debug session '${sessionId}'.`
            )
          );
          setSessionData(null);
        }
      } finally {
        if (!isBackground) {
          setLoading(false);
        }
      }
    },
    [sessionId]
  );

  useEffect(() => {
    let active = true;

    if (!sessionId) {
      getDebugSessions()
        .then((allSessions) => {
          if (!active) return;
          const list = allSessions || [];
          setSessions(list);
          if (list.length > 0) {
            navigate(`/debug/${list[0].id}`, { replace: true });
          } else {
            setSessionData(null);
            setError('');
            setLoading(false);
          }
        })
        .catch((err) => {
          if (!active) return;
          setError(getApiErrorMessage(err, 'Failed to load debug sessions.'));
          setLoading(false);
        });
      return () => {
        active = false;
      };
    }

    Promise.all([getDebugSession(sessionId), getDebugSessions()])
      .then(([detail, allSessions]) => {
        if (!active) return;
        setSessionData(detail);
        setSessions(allSessions || []);
        setError('');
      })
      .catch((err) => {
        if (!active) return;
        setError(
          getApiErrorMessage(
            err,
            `Failed to load debug session '${sessionId}'.`
          )
        );
        setSessionData(null);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [sessionId, navigate]);

  // Real-time polling when agent investigation or patch application is active
  useEffect(() => {
    const isWorking =
      isRunningAgent ||
      isApplyingPatch ||
      sessionData?.status === 'INVESTIGATING';
    if (!isWorking) return;

    const interval = setInterval(() => {
      fetchSessionDetails(true);
    }, 1500);

    return () => clearInterval(interval);
  }, [isRunningAgent, isApplyingPatch, sessionData?.status, fetchSessionDetails]);

  const handleStartAgent = async () => {
    try {
      setIsRunningAgent(true);
      setError('');
      await startDebugSession(sessionId);
      await fetchSessionDetails();
    } catch (err) {
      setError(getApiErrorMessage(err, 'Failed to start autonomous debugging.'));
    } finally {
      setIsRunningAgent(false);
    }
  };

  const handleApplyPatch = async () => {
    try {
      setIsApplyingPatch(true);
      setError('');
      const res = await applyPatch(sessionId);
      await fetchSessionDetails();
      if (res?.status === 'FAILED' && res?.rolled_back) {
        setError(
          `Patch verification failed (${
            res.reason || 'tests failed'
          }) and was automatically rolled back.`
        );
      }
    } catch (err) {
      setError(getApiErrorMessage(err, 'Failed to apply patch.'));
    } finally {
      setIsApplyingPatch(false);
    }
  };

  const handleRejectPatch = async () => {
    try {
      setLoading(true);
      setError('');
      await resetDebugSession(sessionId);
      await fetchSessionDetails();
    } catch (err) {
      setError(
        getApiErrorMessage(err, 'Failed to reject patch / reset session.')
      );
      setLoading(false);
    }
  };

  const handleRunTestsManually = async () => {
    try {
      setIsRunningTests(true);
      setError('');
      await runTests(sessionId);
      await fetchSessionDetails();
    } catch (err) {
      setError(getApiErrorMessage(err, 'Failed to execute tests.'));
    } finally {
      setIsRunningTests(false);
    }
  };

  const handleConfirmReset = async () => {
    try {
      setIsResetting(true);
      setError('');
      await resetDebugSession(sessionId);
      await fetchSessionDetails();
      setIsResetModalOpen(false);
    } catch (err) {
      setError(getApiErrorMessage(err, 'Failed to reset session.'));
    } finally {
      setIsResetting(false);
    }
  };

  if (loading && !sessionData && !error) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-28 w-full" />
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-7">
            <Skeleton className="h-96 w-full" />
          </div>
          <div className="lg:col-span-5 space-y-6">
            <Skeleton className="h-44 w-full" />
            <Skeleton className="h-44 w-full" />
          </div>
        </div>
      </div>
    );
  }

  if (!sessionData && error) {
    return (
      <div className="space-y-4">
        <ErrorBanner message={error} onRetry={fetchSessionDetails} />
      </div>
    );
  }

  if (!sessionId && !loading && !sessionData) {
    return (
      <div className="rounded-md bg-[var(--surface-primary)] border border-[var(--border-subtle)] p-8 text-center space-y-4">
        <div className="mx-auto w-10 h-10 rounded-md bg-[var(--surface-secondary)] border border-[var(--border-strong)] flex items-center justify-center text-[var(--accent-text)]">
          <Sparkles className="w-5 h-5" />
        </div>
        <div className="space-y-1.5 max-w-md mx-auto">
          <h2 className="text-[15px] font-semibold text-[var(--text-primary)]">
            No Debugging Sessions Yet
          </h2>
          <p className="text-[13px] text-[var(--text-secondary)] leading-relaxed">
            Register a Python project, scan for failing tests, and launch a debugging session from any open issue.
          </p>
        </div>
        <div className="flex items-center justify-center gap-3 pt-1">
          <Button variant="outline" size="sm" onClick={() => navigate('/projects')}>
            Go to Projects
          </Button>
          <Button variant="primary" size="sm" onClick={() => navigate('/issues')}>
            Browse Issues
          </Button>
        </div>
      </div>
    );
  }

  const issue = sessionData?.issue;
  const steps = sessionData?.steps || [];
  const hypotheses = sessionData?.hypotheses || [];
  const patches = sessionData?.patches || [];
  const testRuns = sessionData?.test_runs || [];
  const attempts = sessionData?.attempts || [];
  const isVerified = sessionData?.status === 'VERIFIED';
  const isPartial = sessionData?.status === 'PARTIAL';
  const isFailed = sessionData?.status === 'FAILED';
  const isIdle = sessionData?.status === 'IDLE';

  let resolutionSummary = null;
  if (sessionData?.resolution_summary) {
    try {
      resolutionSummary = JSON.parse(sessionData.resolution_summary);
    } catch {
      resolutionSummary = null;
    }
  }

  return (
    <div className="space-y-6">
      <ErrorBanner message={error} onRetry={fetchSessionDetails} />

      {/* Workspace Header / Session Command Center */}
      <div className="surface-card p-5 space-y-4">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div className="space-y-1.5 min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-mono text-xs font-medium text-[var(--accent-text)] bg-[var(--accent-soft)] px-2 py-0.5 rounded border border-[var(--accent-border)]">
                {sessionId}
              </span>
              <Badge
                variant={
                  isVerified
                    ? 'verified'
                    : isPartial
                    ? 'warning'
                    : isFailed
                    ? 'failed'
                    : sessionData?.status === 'INVESTIGATING'
                    ? 'investigating'
                    : sessionData?.status === 'PATCH_GENERATED'
                    ? 'patch_generated'
                    : 'idle'
                }
                showDot
              >
                {sessionData?.status || 'IDLE'}
              </Badge>
              {sessionData?.ai_provider && (
                <span className="text-xs font-mono text-[var(--text-muted)]">
                  via {sessionData.ai_provider}
                </span>
              )}
            </div>

            <h1 className="text-base sm:text-lg font-semibold text-[var(--text-primary)] tracking-tight truncate">
              {issue?.title || sessionData?.issue_id || 'Autonomous Debugging Session'}
            </h1>

            {issue?.error_message && (
              <div className="flex items-center gap-2 text-xs font-mono text-[var(--error-text)]">
                <AlertOctagon className="w-3.5 h-3.5 text-[var(--error-strong)] shrink-0" />
                <span className="truncate">{issue.error_message}</span>
              </div>
            )}
          </div>

          {/* Action Bar & Quick Session Switcher */}
          <div className="flex flex-wrap items-center gap-2.5 shrink-0">
            {sessions.length > 0 && (
              <select
                value={sessionId}
                onChange={(e) => navigate(`/debug/${e.target.value}`)}
                className="bg-[var(--surface-input)] text-[var(--text-primary)] font-mono text-xs px-2.5 py-1.5 rounded border border-[var(--border-strong)] focus:outline-none focus:border-[var(--accent-primary)]"
              >
                {sessions.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.id}: {s.issue?.title || s.issue_id}
                  </option>
                ))}
              </select>
            )}

            {isIdle && steps.length === 0 ? (
              <Button
                variant="primary"
                size="sm"
                icon={Sparkles}
                loading={isRunningAgent}
                onClick={handleStartAgent}
              >
                {isRunningAgent ? 'Investigating...' : 'Start Debugging'}
              </Button>
            ) : (
              <div className="flex items-center gap-2">
                <Button
                  variant="subtle"
                  size="sm"
                  icon={RotateCcw}
                  onClick={() => setIsResetModalOpen(true)}
                >
                  Reset / Rollback
                </Button>

                {sessionData?.status === 'PATCH_GENERATED' && (
                  <Button
                    variant="primary"
                    size="sm"
                    icon={Play}
                    loading={isApplyingPatch}
                    onClick={handleApplyPatch}
                  >
                    Apply &amp; Verify
                  </Button>
                )}
              </div>
            )}
          </div>
        </div>

        {/* Workspace View Filter Tabs */}
        <div className="flex items-center justify-between pt-3 border-t border-[var(--border-subtle)]">
          <Tabs
            size="sm"
            activeTab={activeTab}
            onChange={setActiveTab}
            tabs={[
              { id: 'all', label: 'Full Workspace' },
              { id: 'reasoning', label: 'Hypothesis & Timeline', badge: steps.length },
              { id: 'patch', label: 'Patch Review', badge: patches.length },
              { id: 'tests', label: 'Pytest & Attempts', badge: attempts.length },
            ]}
          />

          <span className="text-xs font-sans text-[var(--text-secondary)] hidden sm:inline">
            Target Repo: <span className="font-mono text-[var(--text-primary)]">{issue?.project_id || 'Local Sandbox'}</span>
          </span>
        </div>
      </div>

      {/* Cross-Issue Verification & Resolution Summary */}
      {resolutionSummary && (isVerified || isPartial) && (
        <div
          className={`rounded-md border p-4 space-y-3 ${
            resolutionSummary.partial_resolution || isPartial
              ? 'status-warning'
              : 'status-verified'
          }`}
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              {resolutionSummary.partial_resolution || isPartial ? (
                <AlertTriangle className="w-4 h-4 text-[var(--warning-strong)] shrink-0" />
              ) : (
                <CheckCircle2 className="w-4 h-4 text-[var(--success-strong)] shrink-0" />
              )}
              <span className="text-[13px] font-semibold text-[var(--text-primary)] font-sans">
                {resolutionSummary.partial_resolution || isPartial
                  ? 'Patch Applied – Partial Resolution'
                  : 'Patch Applied & Verified'}
              </span>
            </div>
            <div className="flex flex-wrap items-center gap-3 text-xs font-mono tabular-nums text-[var(--text-secondary)]">
              <span>{resolutionSummary.issues_checked} issues checked</span>
              <span className="text-[var(--success-strong)] font-semibold">
                {resolutionSummary.issues_resolved_count} resolved
                {resolutionSummary.auto_resolved_count > 0
                  ? ` (${resolutionSummary.auto_resolved_count} auto-resolved)`
                  : ''}
              </span>
              <span className={resolutionSummary.issues_remaining_count > 0 ? 'text-[var(--warning-strong)] font-semibold' : ''}>
                {resolutionSummary.issues_remaining_count} remaining
              </span>
            </div>
          </div>

          {resolutionSummary.resolved_issues?.length > 0 && (
            <div className="flex flex-wrap gap-2">
              {resolutionSummary.resolved_issues.map((ri) => (
                <span
                  key={ri.id}
                  className="inline-flex items-center gap-1.5 text-[11.5px] font-mono bg-[var(--surface-elevated)] border border-[var(--success-border)] text-[var(--success-text)] px-2 py-0.5 rounded"
                >
                  <span>{ri.id}</span>
                  {ri.test_name && <span className="text-[var(--text-secondary)]">({ri.test_name})</span>}
                  {ri.auto_resolved && (
                    <span className="text-[10.5px] font-sans text-[var(--success-strong)]">auto-resolved</span>
                  )}
                </span>
              ))}
              {resolutionSummary.unresolved_issues?.map((ui) => (
                <span
                  key={ui.id}
                  className="inline-flex items-center gap-1.5 text-[11.5px] font-mono bg-[var(--surface-elevated)] border border-[var(--warning-border)] text-[var(--warning-text)] px-2 py-0.5 rounded"
                >
                  <span>{ui.id}</span>
                  {ui.test_name && <span className="text-[var(--text-secondary)]">({ui.test_name})</span>}
                  <span className="text-[10px] font-sans text-[var(--warning-strong)]">still open</span>
                </span>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Main Workspace Panels */}
      {(activeTab === 'all' || activeTab === 'reasoning') && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          <div className="lg:col-span-7 space-y-6">
            <AgentTimeline steps={steps} isRunning={isRunningAgent} />
          </div>
          <div className="lg:col-span-5 space-y-6">
            <RootCauseCard hypotheses={hypotheses} />
            <SourceCodeContextCard sessionData={sessionData} />
          </div>
        </div>
      )}

      {(activeTab === 'all' || activeTab === 'patch') && (
        <PatchDiffView
          patches={patches}
          onApplyPatch={handleApplyPatch}
          onRejectPatch={handleRejectPatch}
          isApplying={isApplyingPatch}
          isVerified={isVerified || isPartial}
        />
      )}

      {(activeTab === 'all' || activeTab === 'tests') && (
        <div className="space-y-6">
          <AttemptHistoryCard attempts={attempts} />
          <TestResultCard
            testRuns={testRuns}
            onRunTests={handleRunTestsManually}
            isRunning={isRunningTests}
          />
        </div>
      )}

      {/* Destructive Reset Confirmation Modal */}
      <Modal
        isOpen={isResetModalOpen}
        onClose={() => setIsResetModalOpen(false)}
        title="Reset Session &amp; Rollback Baseline"
        description="Are you sure you want to reset this debugging session? This will roll back any applied patches to their original state and reset the attempt history to IDLE."
        confirmText="Confirm Reset &amp; Rollback"
        cancelText="Cancel"
        onConfirm={handleConfirmReset}
        loading={isResetting}
        variant="destructive"
      />
    </div>
  );
};

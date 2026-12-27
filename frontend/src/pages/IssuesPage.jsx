import React, { useEffect, useState, useCallback, useMemo } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import {
  Bug,
  Terminal,
  Search,
  ArrowRight,
  RefreshCw,
  AlertOctagon,
  Sparkles,
} from 'lucide-react';
import { ErrorBanner } from '../components/ErrorBanner';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { Card, CardHeader, CardContent } from '../components/ui/Card';
import { Skeleton } from '../components/ui/Skeleton';
import {
  getProjects,
  getIssues,
  getDebugSessions,
  createDebugSession,
  getApiErrorMessage,
} from '../api/client';

export const IssuesPage = () => {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const projectIdParam = searchParams.get('projectId') || '';

  const [projects, setProjects] = useState([]);
  const [issues, setIssues] = useState([]);
  const [sessions, setSessions] = useState([]);
  const [selectedIssueId, setSelectedIssueId] = useState('');
  const [searchQuery, setSearchQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState('ALL'); // 'ALL' | 'OPEN' | 'RESOLVED'
  const [loading, setLoading] = useState(true);
  const [startingSession, setStartingSession] = useState(false);
  const [error, setError] = useState('');

  const selectedProjectId = useMemo(() => {
    if (!projectIdParam) return '';
    if (projects.length === 0) return projectIdParam;
    return projects.some((p) => p.id === projectIdParam) ? projectIdParam : '';
  }, [projectIdParam, projects]);

  const fetchData = useCallback(async () => {
    try {
      setLoading(true);
      setError('');
      const [projData, issueData, sessData] = await Promise.all([
        getProjects(),
        getIssues(),
        getDebugSessions(),
      ]);
      setProjects(projData || []);
      setIssues(issueData || []);
      setSessions(sessData || []);
    } catch (err) {
      setError(getApiErrorMessage(err, 'Failed to load issues.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    Promise.all([getProjects(), getIssues(), getDebugSessions()])
      .then(([projData, issueData, sessData]) => {
        if (!active) return;
        setProjects(projData || []);
        setIssues(issueData || []);
        setSessions(sessData || []);
        setError('');
      })
      .catch((err) => {
        if (!active) return;
        setError(getApiErrorMessage(err, 'Failed to load issues.'));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  // Filter issues by project, search query, and status
  const filteredIssues = useMemo(() => {
    return issues.filter((issue) => {
      if (selectedProjectId && issue.project_id !== selectedProjectId) {
        return false;
      }
      if (statusFilter !== 'ALL' && issue.status !== statusFilter) {
        return false;
      }
      if (searchQuery.trim()) {
        const q = searchQuery.toLowerCase();
        const matchTitle = issue.title?.toLowerCase().includes(q);
        const matchId = issue.id?.toLowerCase().includes(q);
        const matchErr = issue.error_message?.toLowerCase().includes(q);
        if (!matchTitle && !matchId && !matchErr) return false;
      }
      return true;
    });
  }, [issues, selectedProjectId, statusFilter, searchQuery]);

  const activeIssue =
    filteredIssues.find((i) => i.id === selectedIssueId) || filteredIssues[0];

  const handleProjectFilterChange = (newProjectId) => {
    if (newProjectId) {
      setSearchParams({ projectId: newProjectId });
    } else {
      setSearchParams({});
    }
  };

  const handleStartDebugging = async () => {
    if (!activeIssue) return;
    try {
      setStartingSession(true);
      setError('');
      const existingSession = sessions.find((s) => s.issue_id === activeIssue.id);
      if (existingSession) {
        navigate(`/debug/${existingSession.id}`);
        return;
      }
      const created = await createDebugSession(activeIssue.id);
      navigate(`/debug/${created.id}`);
    } catch (err) {
      setError(
        getApiErrorMessage(
          err,
          'Failed to initialize autonomous debug session for this issue.'
        )
      );
    } finally {
      setStartingSession(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-base sm:text-lg font-semibold text-[var(--text-primary)] tracking-tight">
            Defect Tracker &amp; Exceptions
          </h1>
          <p className="text-xs text-[var(--text-secondary)] mt-0.5">
            Traceback telemetry, failure outputs, and one-click autonomous debugging agent launch
          </p>
        </div>

        <Button
          variant="secondary"
          size="sm"
          icon={RefreshCw}
          onClick={fetchData}
          disabled={loading}
        >
          Refresh Defects
        </Button>
      </div>

      <ErrorBanner message={error} onRetry={fetchData} />

      {/* Filter Toolbar */}
      <div className="flex flex-col md:flex-row items-stretch md:items-center justify-between gap-3 surface-card p-3">
        {/* Search Input */}
        <div className="relative flex-1 max-w-md">
          <Search className="w-3.5 h-3.5 text-[var(--text-muted)] absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search defects by title, exception, or ID..."
            className="w-full bg-[var(--surface-input)] border border-[var(--border-subtle)] rounded-md px-3 py-1.5 pl-8 text-[13px] text-[var(--text-primary)] placeholder-[var(--text-muted)] focus:outline-none focus:border-[var(--accent-primary)] transition-colors"
          />
        </div>

        {/* Project & Status Selectors */}
        <div className="flex flex-wrap items-center gap-2">
          {projects.length > 0 && (
            <select
              value={selectedProjectId}
              onChange={(e) => handleProjectFilterChange(e.target.value)}
              className="bg-[var(--surface-input)] text-[var(--text-primary)] text-[13px] font-sans px-2.5 py-1.5 rounded-md border border-[var(--border-subtle)] focus:outline-none focus:border-[var(--accent-primary)]"
            >
              <option value="">All Monitored Projects</option>
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          )}

          <div className="inline-flex items-center p-0.5 bg-[var(--surface-code)] border border-[var(--border-subtle)] rounded">
            {['ALL', 'OPEN', 'RESOLVED'].map((st) => (
              <button
                key={st}
                onClick={() => setStatusFilter(st)}
                className={`px-2 py-1 text-[11px] font-sans font-medium rounded transition-colors ${
                  statusFilter === st
                    ? 'bg-[var(--surface-secondary)] text-[var(--text-primary)] font-semibold border border-[var(--border-strong)]'
                    : 'text-[var(--text-secondary)] hover:text-white'
                }`}
              >
                {st}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Main Content Split Pane */}
      {loading ? (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-5 space-y-3">
            <Skeleton className="h-24 w-full" />
            <Skeleton className="h-24 w-full" />
            <Skeleton className="h-24 w-full" />
          </div>
          <div className="lg:col-span-7">
            <Skeleton className="h-96 w-full" />
          </div>
        </div>
      ) : filteredIssues.length === 0 ? (
        <div className="surface-card p-10 text-center space-y-3">
          <p className="text-xs text-[var(--text-secondary)] font-sans">
            No defects matching your current filter criteria.
          </p>
          <Button
            variant="secondary"
            size="sm"
            iconRight={ArrowRight}
            onClick={() => navigate(selectedProjectId ? `/projects?projectId=${encodeURIComponent(selectedProjectId)}` : '/projects')}
          >
            Scan a Project for Errors
          </Button>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          {/* Issue List Column */}
          <div className="lg:col-span-5 space-y-2.5 max-h-[calc(100vh-280px)] overflow-y-auto pr-1">
            <div className="text-[11px] font-sans font-medium uppercase tracking-wider text-[var(--text-secondary)] px-1 flex items-center justify-between">
              <span>Defects ({filteredIssues.length})</span>
              <span className="text-[var(--text-muted)] font-sans">Click to inspect</span>
            </div>

            {filteredIssues.map((issue) => {
              const isSelected = issue.id === activeIssue?.id;
              const hasSession = sessions.some((s) => s.issue_id === issue.id);

              return (
                <div
                  key={issue.id}
                  onClick={() => setSelectedIssueId(issue.id)}
                  className={`p-3.5 rounded-md border transition-colors cursor-pointer ${
                    isSelected
                      ? 'bg-[var(--surface-secondary)] border-[var(--accent-primary)]'
                      : 'bg-[var(--surface-primary)] border-[var(--border-subtle)] hover:border-[var(--border-strong)]'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs text-[var(--accent-text)] font-medium">
                      {issue.id}
                    </span>
                    <Badge
                      variant={issue.status === 'RESOLVED' ? 'verified' : 'failed'}
                      size="xs"
                    >
                      {issue.status}
                    </Badge>
                  </div>

                  <h3 className="font-semibold text-xs text-[var(--text-primary)] mt-1.5 line-clamp-1 font-sans">
                    {issue.title}
                  </h3>

                  <p className="text-[11px] text-[var(--text-secondary)] line-clamp-2 mt-1 leading-relaxed font-sans">
                    {issue.description}
                  </p>

                  <div className="mt-2.5 pt-2 border-t border-[var(--border-subtle)] flex items-center justify-between text-[11px] text-[var(--text-secondary)]">
                    <span className="font-mono">{issue.project_id}</span>
                    {hasSession && (
                      <span className="text-[var(--accent-text)] font-sans flex items-center gap-1">
                        <Terminal className="w-3 h-3" />
                        <span>Session active</span>
                      </span>
                    )}
                  </div>
                </div>
              );
            })}
          </div>

          {/* Active Issue Details Panel */}
          {activeIssue && (
            <div className="lg:col-span-7 space-y-4">
              <Card variant="primary">
                <CardHeader
                  title={activeIssue.title}
                  subtitle={`Target: ${activeIssue.project_id}`}
                  icon={Bug}
                  badge={
                    <Badge
                      variant={
                        activeIssue.status === 'RESOLVED' ? 'verified' : 'failed'
                      }
                      size="xs"
                    >
                      {activeIssue.status}
                    </Badge>
                  }
                  actions={
                    <Button
                      variant="primary"
                      size="sm"
                      icon={Sparkles}
                      iconRight={ArrowRight}
                      loading={startingSession}
                      onClick={handleStartDebugging}
                    >
                      Launch Debug Session
                    </Button>
                  }
                />

                <CardContent className="space-y-4">
                  <div>
                    <h4 className="text-[10px] font-sans font-medium uppercase text-[var(--text-secondary)] tracking-wider">
                      Defect Summary
                    </h4>
                    <p className="text-xs text-[var(--text-primary)] mt-1 leading-relaxed font-sans">
                      {activeIssue.description}
                    </p>
                    {(activeIssue.test_file || activeIssue.test_name) && (
                      <div className="mt-2 flex flex-wrap items-center gap-2 text-[11px] font-mono text-[var(--text-secondary)]">
                        {activeIssue.test_file && (
                          <span className="bg-[var(--surface-code)] border border-[var(--border-subtle)] px-2 py-0.5 rounded">
                            Test File: {activeIssue.test_file}
                          </span>
                        )}
                        {activeIssue.test_name && (
                          <span className="bg-[var(--surface-input)] border border-[var(--border-subtle)] px-2 py-0.5 rounded text-[var(--text-primary)]">
                            Test Case: {activeIssue.test_name}
                          </span>
                        )}
                        {activeIssue.resolved_by_session_id && (
                          <span className="bg-emerald-500/10 border border-emerald-500/25 px-2 py-0.5 rounded text-[var(--success-text)]">
                            Resolved by: {activeIssue.resolved_by_session_id}
                          </span>
                        )}
                      </div>
                    )}
                  </div>

                  {activeIssue.error_message && (
                    <div className="space-y-1.5">
                      <h4 className="text-[10px] font-sans font-medium uppercase text-[var(--error-strong)] tracking-wider flex items-center gap-1.5">
                        <AlertOctagon className="w-3.5 h-3.5" />
                        <span>Runtime Exception Signal</span>
                      </h4>
                      <div className="p-2.5 rounded bg-rose-500/10 border border-rose-500/20 font-mono text-xs text-[var(--error-text)]">
                        {activeIssue.error_message}
                      </div>
                    </div>
                  )}

                  {activeIssue.stack_trace && (
                    <div className="space-y-1.5">
                      <div className="flex items-center justify-between">
                        <h4 className="text-[10px] font-sans font-medium uppercase text-[var(--text-secondary)] tracking-wider">
                          Captured Stack Trace
                        </h4>
                        <span className="text-[10px] font-sans text-[var(--text-secondary)]">
                          Telemetry Traceback
                        </span>
                      </div>
                      <div className="code-editor-panel p-3 text-[11px] text-[var(--text-primary)] overflow-x-auto whitespace-pre leading-relaxed max-h-64 font-mono">
                        {activeIssue.stack_trace}
                      </div>
                    </div>
                  )}
                </CardContent>
              </Card>
            </div>
          )}
        </div>
      )}
    </div>
  );
};

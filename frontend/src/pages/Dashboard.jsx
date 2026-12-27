import React, { useEffect, useState, useCallback } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  FolderGit2,
  Bug,
  Terminal,
  CheckCircle2,
  ArrowRight,
  RefreshCw,
  Sparkles,
  Activity,
} from 'lucide-react';
import { ErrorBanner } from '../components/ErrorBanner';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { Card, CardHeader } from '../components/ui/Card';
import { Skeleton, TableSkeleton } from '../components/ui/Skeleton';
import { getProjects, getIssues, getDebugSessions, getApiErrorMessage } from '../api/client';

export const Dashboard = () => {
  const navigate = useNavigate();
  const [projects, setProjects] = useState([]);
  const [issues, setIssues] = useState([]);
  const [sessions, setSessions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const fetchDashboardData = useCallback(async () => {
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
      setError(getApiErrorMessage(err, 'Failed to load dashboard data.'));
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
        setError(getApiErrorMessage(err, 'Failed to load dashboard data.'));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  // Derived metrics from actual backend API responses
  const totalProjects = projects.length;
  const totalIssues = issues.length;
  const openIssues = issues.filter((i) => i.status === 'OPEN').length;
  const resolvedIssues = issues.filter((i) => i.status === 'RESOLVED').length;

  const totalSessions = sessions.length;
  const verifiedSessions = sessions.filter((s) => s.status === 'VERIFIED').length;
  const failedSessions = sessions.filter((s) => s.status === 'FAILED').length;
  const activeSessions = sessions.filter(
    (s) => s.status === 'INVESTIGATING' || s.status === 'PATCH_GENERATED' || s.status === 'APPLIED'
  ).length;

  const firstSessionId = sessions[0]?.id || null;

  return (
    <div className="space-y-6">
      <ErrorBanner message={error} onRetry={fetchDashboardData} />

      {/* Page Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-5 border-b border-[var(--border-subtle)]">
        <div className="space-y-1 max-w-2xl">
          <h1 className="text-xl font-semibold text-[var(--text-primary)] tracking-[-0.015em]">
            Autonomous Debugging &amp; Repair Console
          </h1>
          <p className="text-[13.5px] text-[var(--text-secondary)] leading-relaxed">
            Localizes defects from runtime stack traces, synthesizes AST-validated patches, and verifies fixes across test suites.
          </p>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          <Button
            variant="outline"
            size="sm"
            icon={RefreshCw}
            onClick={fetchDashboardData}
            disabled={loading}
          >
            Refresh
          </Button>
          <Button
            variant="primary"
            size="sm"
            icon={Sparkles}
            iconRight={ArrowRight}
            onClick={() => navigate(firstSessionId ? `/debug/${firstSessionId}` : '/debug')}
          >
            Launch Workspace
          </Button>
        </div>
      </div>

      {/* Unified Metrics Strip */}
      <div className="bg-[var(--surface-primary)] border border-[var(--border-subtle)] rounded-md grid grid-cols-2 lg:grid-cols-4 divide-y lg:divide-y-0 lg:divide-x divide-[var(--border-subtle)]">
        <div className="p-4">
          <div className="flex items-center justify-between gap-2">
            <span className="text-xs font-medium text-[var(--text-secondary)]">Repositories</span>
            <FolderGit2 className="w-4 h-4 text-[var(--text-muted)]" />
          </div>
          <div className="mt-2 text-2xl font-semibold text-[var(--text-primary)] tabular-nums">
            {loading ? '...' : error ? '-' : totalProjects}
          </div>
          <p className="text-xs text-[var(--text-muted)] mt-1">
            {loading ? 'Scanning targets...' : error ? 'Unavailable' : 'Registered Python projects'}
          </p>
        </div>

        <div className="p-4">
          <div className="flex items-center justify-between gap-2">
            <span className="text-xs font-medium text-[var(--text-secondary)]">Detected Defects</span>
            <Bug className="w-4 h-4 text-[var(--text-muted)]" />
          </div>
          <div className="mt-2 text-2xl font-semibold text-[var(--text-primary)] tabular-nums">
            {loading ? '...' : error ? '-' : totalIssues}
          </div>
          <p className="text-xs text-[var(--text-muted)] mt-1">
            {loading ? 'Querying issues...' : error ? 'Unavailable' : `${openIssues} open, ${resolvedIssues} resolved`}
          </p>
        </div>

        <div className="p-4">
          <div className="flex items-center justify-between gap-2">
            <span className="text-xs font-medium text-[var(--text-secondary)]">Debug Sessions</span>
            <Terminal className="w-4 h-4 text-[var(--text-muted)]" />
          </div>
          <div className="mt-2 text-2xl font-semibold text-[var(--text-primary)] tabular-nums">
            {loading ? '...' : error ? '-' : totalSessions}
          </div>
          <p className="text-xs text-[var(--text-muted)] mt-1">
            {loading ? 'Fetching sessions...' : error ? 'Unavailable' : `${activeSessions} active investigations`}
          </p>
        </div>

        <div className="p-4">
          <div className="flex items-center justify-between gap-2">
            <span className="text-xs font-medium text-[var(--text-secondary)]">Verified Patches</span>
            <CheckCircle2
              className={`w-4 h-4 ${!loading && !error && verifiedSessions > 0 ? 'text-[var(--accent-text)]' : 'text-[var(--text-muted)]'}`}
            />
          </div>
          <div
            className={`mt-2 text-2xl font-semibold tabular-nums ${
              !loading && !error && verifiedSessions > 0 ? 'text-[var(--accent-text)]' : 'text-[var(--text-primary)]'
            }`}
          >
            {loading ? '...' : error ? '-' : verifiedSessions}
          </div>
          <p className="text-xs text-[var(--text-muted)] mt-1">
            {loading ? 'Checking test suites...' : error ? 'Unavailable' : `${failedSessions} safe rollbacks`}
          </p>
        </div>
      </div>

      {/* Project Overview */}
      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-[15px] font-semibold text-[var(--text-primary)]">
            Registered Projects
          </h2>
          <Link
            to="/projects"
            className="text-xs text-[var(--text-secondary)] hover:text-[var(--accent-text)] transition-colors flex items-center gap-1 font-medium"
          >
            <span>All Projects</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>

        {loading ? (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3.5">
            <Skeleton className="h-28 w-full" />
            <Skeleton className="h-28 w-full" />
            <Skeleton className="h-28 w-full" />
          </div>
        ) : projects.length === 0 ? (
          <div className="surface-card p-6 text-center text-[13px] text-[var(--text-secondary)]">
            No projects registered in the database.
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3.5">
            {projects.map((proj) => {
              const projIssues = issues.filter((i) => i.project_id === proj.id);
              const openCount = projIssues.filter((i) => i.status === 'OPEN').length;

              return (
                <div
                  key={proj.id}
                  onClick={() => navigate(`/projects?projectId=${proj.id}`)}
                  className="surface-card p-4 hover:border-[var(--border-strong)] transition-colors cursor-pointer group flex flex-col justify-between space-y-3"
                >
                  <div className="space-y-1.5">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-[13.5px] text-[var(--text-primary)] group-hover:text-[var(--accent-text)] transition-colors truncate">
                        {proj.name}
                      </span>
                      <Badge variant="neutral" size="xs">
                        {proj.framework || proj.language}
                      </Badge>
                    </div>
                    <p className="text-xs text-[var(--text-secondary)] line-clamp-2 leading-relaxed">
                      {proj.description}
                    </p>
                  </div>

                  <div className="flex items-center justify-between pt-2.5 border-t border-[var(--border-subtle)] text-xs text-[var(--text-secondary)]">
                    <span className="truncate font-mono text-[11.5px]">{proj.id}</span>
                    <span className={`font-sans ${openCount > 0 ? 'text-[var(--warning-strong)] font-medium' : 'text-[var(--accent-text)]'}`}>
                      {openCount} {openCount === 1 ? 'open bug' : 'open bugs'}
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Recent Debugging Sessions Table */}
      <Card variant="primary">
        <CardHeader
          title="Recent Debugging Sessions"
          subtitle="Chronological log of agent investigations, patch validations, and test outcomes"
          icon={Activity}
          actions={
            <Link
              to="/history"
              className="text-xs text-[var(--text-secondary)] hover:text-[var(--accent-text)] transition-colors flex items-center gap-1 font-medium"
            >
              <span>Full Audit Trail</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          }
        />

        {loading ? (
          <TableSkeleton rows={3} cols={5} />
        ) : error ? (
          <div className="p-8 text-center text-[13px] text-[var(--error-text)] space-y-3">
            <p>Could not connect to backend API server: {error}</p>
            <Button variant="destructive" size="sm" onClick={fetchDashboardData}>
              Retry Connection
            </Button>
          </div>
        ) : sessions.length === 0 ? (
          <div className="p-8 text-center text-[13px] text-[var(--text-secondary)]">
            No debugging sessions recorded yet in database.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-[13px]">
              <thead>
                <tr className="border-b border-[var(--border-subtle)] text-[var(--text-secondary)] font-sans font-medium text-xs bg-[var(--surface-code-header)]">
                  <th className="py-2.5 px-4 font-medium">Session ID</th>
                  <th className="py-2.5 px-4 font-medium">Defect</th>
                  <th className="py-2.5 px-4 font-medium">AI Runtime</th>
                  <th className="py-2.5 px-4 font-medium">Status</th>
                  <th className="py-2.5 px-4 font-medium text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)] text-[var(--text-primary)]">
                {sessions.map((sess) => (
                  <tr
                    key={sess.id}
                    className="hover:bg-[var(--surface-hover)]/60 transition-colors group"
                  >
                    <td className="py-3 px-4 font-mono text-xs text-[var(--accent-text)]">
                      {sess.id}
                    </td>
                    <td className="py-3 px-4 max-w-xs truncate text-[var(--text-primary)]">
                      {sess.issue?.title || sess.issue_id}
                    </td>
                    <td className="py-3 px-4 font-mono text-xs text-[var(--text-secondary)]">
                      {sess.ai_provider || 'Autonomous Mode'}
                    </td>
                    <td className="py-3 px-4">
                      <Badge
                        variant={
                          sess.status === 'VERIFIED'
                            ? 'verified'
                            : sess.status === 'PARTIAL'
                            ? 'warning'
                            : sess.status === 'FAILED'
                            ? 'failed'
                            : sess.status === 'PATCH_GENERATED'
                            ? 'patch_generated'
                            : sess.status === 'INVESTIGATING'
                            ? 'investigating'
                            : 'neutral'
                        }
                        showDot={true}
                      >
                        {sess.status}
                      </Badge>
                    </td>
                    <td className="py-3 px-4 text-right">
                      <Button
                        variant="subtle"
                        size="xs"
                        iconRight={ArrowRight}
                        onClick={() => navigate(`/debug/${sess.id}`)}
                      >
                        Open Workspace
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
};

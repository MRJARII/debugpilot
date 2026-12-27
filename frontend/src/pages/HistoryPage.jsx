import React, { useEffect, useState, useCallback, useMemo } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Search,
  ArrowRight,
  RefreshCw,
  History,
  FileCode,
} from 'lucide-react';
import { ErrorBanner } from '../components/ErrorBanner';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { Card, CardHeader } from '../components/ui/Card';
import { TableSkeleton } from '../components/ui/Skeleton';
import { getDebugSessions, getApiErrorMessage } from '../api/client';

export const HistoryPage = () => {
  const navigate = useNavigate();
  const [sessions, setSessions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [error, setError] = useState('');

  const fetchHistory = useCallback(async () => {
    try {
      setLoading(true);
      setError('');
      const data = await getDebugSessions();
      setSessions(data || []);
    } catch (err) {
      setError(getApiErrorMessage(err, 'Failed to load debugging history.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    getDebugSessions()
      .then((data) => {
        if (!active) return;
        setSessions(data || []);
        setError('');
      })
      .catch((err) => {
        if (!active) return;
        setError(getApiErrorMessage(err, 'Failed to load debugging history.'));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const filteredSessions = useMemo(() => {
    return sessions.filter((sess) => {
      if (statusFilter !== 'ALL' && sess.status !== statusFilter) {
        return false;
      }
      if (searchQuery.trim()) {
        const q = searchQuery.toLowerCase();
        const matchId = sess.id?.toLowerCase().includes(q);
        const matchTitle = sess.issue?.title?.toLowerCase().includes(q);
        const matchIssueId = sess.issue_id?.toLowerCase().includes(q);
        const matchFile = (sess.patches?.[0]?.affected_file || '')
          .toLowerCase()
          .includes(q);
        if (!matchId && !matchTitle && !matchIssueId && !matchFile) return false;
      }
      return true;
    });
  }, [sessions, statusFilter, searchQuery]);

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-base sm:text-lg font-semibold text-[var(--text-primary)] tracking-tight">
            Debugging Audit Trail &amp; History
          </h1>
          <p className="text-xs text-[var(--text-secondary)] mt-0.5">
            Immutable log of autonomous sessions, synthesized code patches, and pytest verification outcomes
          </p>
        </div>

        <Button
          variant="secondary"
          size="sm"
          icon={RefreshCw}
          onClick={fetchHistory}
          disabled={loading}
        >
          Refresh Audit Log
        </Button>
      </div>

      <ErrorBanner message={error} onRetry={fetchHistory} />

      {/* Filter Toolbar */}
      <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3 surface-card p-3">
        <div className="relative flex-1 max-w-md">
          <Search className="w-3.5 h-3.5 text-[var(--text-muted)] absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search sessions by ID, defect, or target file..."
            className="w-full bg-[var(--surface-input)] border border-[var(--border-subtle)] rounded-md px-3 py-1.5 pl-8 text-[13px] text-[var(--text-primary)] placeholder-[var(--text-muted)] focus:outline-none focus:border-[var(--accent-primary)] transition-colors font-sans"
          />
        </div>

        <div className="inline-flex items-center p-0.5 bg-[var(--surface-code)] border border-[var(--border-subtle)] rounded">
          {['ALL', 'VERIFIED', 'FAILED', 'IDLE'].map((st) => (
            <button
              key={st}
              onClick={() => setStatusFilter(st)}
              className={`px-2.5 py-1 text-[11px] font-sans font-medium rounded transition-colors ${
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

      {/* Audit History Table */}
      <Card variant="primary">
        <CardHeader
          title="Audit Trail Entries"
          subtitle={`Showing ${filteredSessions.length} recorded session(s)`}
          icon={History}
        />

        {loading ? (
          <TableSkeleton rows={4} cols={6} />
        ) : filteredSessions.length === 0 ? (
          <div className="p-12 text-center text-xs text-[var(--text-secondary)]">
            No debugging sessions match the current filter.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-[var(--border-subtle)] text-[var(--text-secondary)] font-sans font-medium text-xs bg-[var(--surface-code-header)]">
                  <th className="py-2.5 px-4 font-medium">Timestamp</th>
                  <th className="py-2.5 px-4 font-medium">Session ID</th>
                  <th className="py-2.5 px-4 font-medium">Defect Title</th>
                  <th className="py-2.5 px-4 font-medium">Culprit File</th>
                  <th className="py-2.5 px-4 font-medium">Attempts</th>
                  <th className="py-2.5 px-4 font-medium">Outcome</th>
                  <th className="py-2.5 px-4 font-medium text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)] text-[var(--text-primary)]">
                {filteredSessions.map((sess) => {
                  const affectedFile =
                    sess.patches?.[0]?.affected_file ||
                    sess.hypotheses?.[0]?.affected_file ||
                    'N/A';
                  const hasPatch = Boolean(
                    sess.patches?.[0]?.affected_file ||
                      sess.hypotheses?.[0]?.affected_file
                  );
                  const attemptCount = sess.attempts?.length || 0;

                  return (
                    <tr
                      key={sess.id}
                      className="hover:bg-[var(--surface-hover)]/60 transition-colors group"
                    >
                      <td className="py-3 px-4 text-[var(--text-secondary)] font-mono tabular-nums text-[11px] whitespace-nowrap">
                        {sess.created_at
                          ? new Date(sess.created_at).toLocaleString([], {
                              dateStyle: 'short',
                              timeStyle: 'short',
                            })
                          : 'N/A'}
                      </td>
                      <td className="py-3 px-4 font-mono text-xs text-[var(--accent-text)] whitespace-nowrap">
                        {sess.id}
                      </td>
                      <td className="py-3 px-4 max-w-xs truncate text-[var(--text-primary)] font-sans text-[13px]">
                        {sess.issue?.title || sess.issue_id}
                      </td>
                      <td className="py-3 px-4 font-mono text-xs text-[var(--text-primary)] truncate max-w-[180px]">
                        {hasPatch ? (
                          <span className="flex items-center gap-1.5 text-[var(--text-primary)]">
                            <FileCode className="w-3.5 h-3.5 text-[var(--accent-text)] shrink-0" />
                            <span className="truncate">{affectedFile}</span>
                          </span>
                        ) : (
                          <span className="text-[var(--text-muted)] italic font-sans">Awaiting Patch</span>
                        )}
                      </td>
                      <td className="py-3 px-4 font-sans text-xs text-[var(--text-secondary)] whitespace-nowrap">
                        {attemptCount > 0 ? (
                          <span className="text-[var(--text-primary)] font-medium font-mono tabular-nums">
                            {attemptCount} iteration{attemptCount > 1 ? 's' : ''}
                          </span>
                        ) : (
                          <span>1 initial run</span>
                        )}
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
                              : 'idle'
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
                          Inspect Workspace
                        </Button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
};

import React, { useState } from 'react';
import {
  GitPullRequest,
  ShieldCheck,
  Play,
  RotateCcw,
} from 'lucide-react';
import { Card, CardHeader, CardContent } from './ui/Card';
import { Badge } from './ui/Badge';
import { Button } from './ui/Button';
import { Tabs } from './ui/Tabs';

const renderUnifiedDiffLines = (diffText = '') => {
  if (!diffText) return null;

  const lines = diffText.split('\n');

  return (
    <div className="font-mono text-xs leading-relaxed divide-y divide-[var(--border-subtle)]/50">
      {lines.map((line, idx) => {
        const isAdded = line.startsWith('+') && !line.startsWith('+++');
        const isRemoved = line.startsWith('-') && !line.startsWith('---');
        const isHunk = line.startsWith('@@');

        const lineClass = isAdded
          ? 'diff-line-add font-medium'
          : isRemoved
          ? 'diff-line-rem font-medium'
          : isHunk
          ? 'diff-line-hunk font-semibold'
          : 'text-[var(--text-primary)] hover:bg-[var(--surface-hover)]/50';

        const prefix = isAdded ? '+' : isRemoved ? '-' : isHunk ? '@' : ' ';

        return (
          <div key={idx} className={`px-3 py-1 flex items-start gap-2.5 ${lineClass}`}>
            <span className="w-4 select-none text-[var(--text-muted)] font-mono text-[11px] shrink-0 text-center">
              {prefix}
            </span>
            <span className="whitespace-pre overflow-x-auto">{line.slice(1) || ' '}</span>
          </div>
        );
      })}
    </div>
  );
};

export const PatchDiffView = ({
  patches = [],
  onApplyPatch,
  onRejectPatch,
  isApplying = false,
  isVerified = false,
}) => {
  const [showFullDiff, setShowFullDiff] = useState(false);
  const [viewMode, setViewMode] = useState('diff'); // 'diff' | 'side-by-side'

  const patch = patches[0];

  if (!patch) {
    return (
      <Card variant="primary">
        <CardHeader
          title="Synthesized Code Patch"
          subtitle="Candidate solution and AST diff inspection"
          icon={GitPullRequest}
          badge={<Badge variant="idle">Awaiting Candidate</Badge>}
        />
        <CardContent>
          <div className="py-8 text-center text-[var(--text-secondary)] text-[13px] font-sans">
            Candidate patch will appear once the autonomous agent completes defect analysis.
          </div>
        </CardContent>
      </Card>
    );
  }

  const isApplied =
    patch.status === 'APPLIED' || patch.status === 'VERIFIED' || isVerified;
  const isRolledBack = patch.status === 'ROLLED_BACK';

  return (
    <Card variant="primary">
      <CardHeader
        title={`Patch Review • ${patch.affected_file}`}
        subtitle={
          patch.affected_function
            ? `Target function: ${patch.affected_function}()`
            : 'Target: Culpable module'
        }
        icon={GitPullRequest}
        badge={
          <div className="flex items-center gap-1.5">
            <Badge variant="verified" size="xs">
              <ShieldCheck className="w-3 h-3 text-[var(--success-strong)] mr-1 inline" />
              AST Validated
            </Badge>
            <Badge
              variant={
                isApplied
                  ? 'verified'
                  : isRolledBack
                  ? 'failed'
                  : 'patch_generated'
              }
              size="xs"
              showDot
            >
              {patch.status}
            </Badge>
          </div>
        }
        actions={
          <Tabs
            size="xs"
            activeTab={viewMode}
            onChange={setViewMode}
            tabs={[
              { id: 'diff', label: 'Unified Diff' },
              { id: 'side-by-side', label: 'Side-by-Side' },
            ]}
          />
        }
      />

      <CardContent className="space-y-4">
        {/* Diff View Content */}
        {viewMode === 'diff' ? (
          <div className="code-editor-panel overflow-hidden">
            <div
              className="px-3.5 py-1.5 border-b border-[var(--border-subtle)] flex items-center justify-between text-xs text-[var(--text-secondary)]"
              style={{ backgroundColor: 'var(--surface-code-header)' }}
            >
              <span className="font-mono text-[11.5px] text-[var(--text-primary)]">
                Unified Diff &bull; {patch.affected_file}
              </span>
              <div className="flex items-center gap-3 font-mono text-[11px]">
                <span className="text-[var(--success-strong)]">+ Added</span>
                <span className="text-[var(--error-strong)]">- Removed</span>
                {patch.diff_text && (
                  <button
                    onClick={() => setShowFullDiff((prev) => !prev)}
                    className="text-[var(--accent-text)] hover:underline cursor-pointer font-sans font-medium text-xs"
                  >
                    {showFullDiff ? 'Collapse' : 'Expand'}
                  </button>
                )}
              </div>
            </div>

            <div
              className={`overflow-x-auto ${
                showFullDiff ? 'max-h-[500px]' : 'max-h-64'
              } overflow-y-auto`}
            >
              {renderUnifiedDiffLines(patch.diff_text || `+ ${patch.after_code}`)}
            </div>
          </div>
        ) : (
          /* Side by Side Comparison */
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <div className="code-editor-panel overflow-hidden" style={{ borderColor: 'var(--error-border)' }}>
              <div className="status-failed px-3 py-1.5 border-b text-[11px] font-sans font-semibold flex items-center justify-between">
                <span>Original Source (Buggy)</span>
                <span className="font-mono">- Baseline</span>
              </div>
              <pre className="p-3 text-[var(--text-primary)] font-mono text-xs overflow-x-auto max-h-64 overflow-y-auto leading-relaxed">
                {patch.before_code}
              </pre>
            </div>

            <div className="code-editor-panel overflow-hidden" style={{ borderColor: 'var(--success-border)' }}>
              <div className="status-verified px-3 py-1.5 border-b text-[11px] font-sans font-semibold flex items-center justify-between">
                <span>Synthesized Patch (Fixed)</span>
                <span className="font-mono">+ Candidate</span>
              </div>
              <pre className="p-3 text-[var(--text-primary)] font-mono text-xs overflow-x-auto max-h-64 overflow-y-auto leading-relaxed">
                {patch.after_code}
              </pre>
            </div>
          </div>
        )}

        {/* Action Controls & Verification CTA */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pt-3 border-t border-[var(--border-subtle)]">
          <p className="text-xs text-[var(--text-secondary)] font-sans">
            {isApplied
              ? 'Candidate patch was applied and confirmed against pytest verification suite.'
              : isRolledBack
              ? 'Patch failed verification and was safely rolled back to preserve the baseline.'
              : 'Review proposed diff. Approving writes patch to target repository and executes pytest.'}
          </p>

          <div className="flex items-center gap-2 shrink-0">
            {onRejectPatch && !isApplied && (
              <Button
                variant="destructive"
                size="sm"
                icon={RotateCcw}
                onClick={onRejectPatch}
              >
                Reject &amp; Reset
              </Button>
            )}

            {!isApplied ? (
              <Button
                variant="primary"
                size="sm"
                icon={Play}
                loading={isApplying}
                onClick={onApplyPatch}
              >
                {isApplying ? 'Applying & Verifying...' : 'Approve & Apply Patch'}
              </Button>
            ) : (
              <Badge variant="verified" size="md" showDot>
                Patch Applied &amp; Verified
              </Badge>
            )}
          </div>
        </div>
      </CardContent>
    </Card>
  );
};

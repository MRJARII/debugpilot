import React, { useState } from 'react';
import { Code2, FileCode, Copy, Check } from 'lucide-react';
import { Card, CardHeader, CardContent } from './ui/Card';
import { Badge } from './ui/Badge';
import { Button } from './ui/Button';

export const SourceCodeContextCard = ({ sessionData }) => {
  const [showFullSource, setShowFullSource] = useState(false);
  const [copied, setCopied] = useState(false);

  const patch = sessionData?.patches?.[0];
  const primaryHypothesis = sessionData?.hypotheses?.[0];
  const steps = sessionData?.steps || [];
  const step3 = steps.find((s) => s.step_number === 3);

  // Derive source file and function
  const affectedFile =
    patch?.affected_file ||
    primaryHypothesis?.affected_file ||
    sessionData?.issue?.stack_trace?.match(/File\s+["']?([^"',\n]+)["']?/)?.[1] ||
    'Target Source File';

  const affectedFunction =
    patch?.affected_function ||
    primaryHypothesis?.affected_function ||
    '';

  const sourceCode = patch?.before_code || '';

  if (!sourceCode && !step3) {
    return (
      <Card variant="primary">
        <CardHeader
          title="Source Code Context"
          subtitle="AST Defect Scope"
          icon={Code2}
          badge={<Badge variant="idle">Awaiting AST Scan</Badge>}
        />
        <CardContent>
          <div className="py-8 text-center text-[var(--text-secondary)] text-xs font-sans">
            Source code surrounding the defect will be captured once the agent begins investigation.
          </div>
        </CardContent>
      </Card>
    );
  }

  const lines = sourceCode ? sourceCode.split('\n') : [];
  const displayedLines = showFullSource ? lines : lines.slice(0, 32);

  const handleCopy = () => {
    if (!sourceCode) return;
    navigator.clipboard.writeText(sourceCode);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <Card variant="primary">
      <CardHeader
        title="Source Code Context"
        subtitle={affectedFunction ? `${affectedFile} → ${affectedFunction}()` : affectedFile}
        icon={Code2}
        badge={
          <Badge variant="accent" size="xs">
            {lines.length > 0 ? `${lines.length} lines` : 'AST Scope'}
          </Badge>
        }
        actions={
          <div className="flex items-center gap-2">
            {lines.length > 32 && (
              <Button
                variant="ghost"
                size="xs"
                onClick={() => setShowFullSource((prev) => !prev)}
              >
                {showFullSource ? 'Show Snippet' : 'View All Lines'}
              </Button>
            )}
            {sourceCode && (
              <Button
                variant="subtle"
                size="xs"
                icon={copied ? Check : Copy}
                onClick={handleCopy}
              >
                {copied ? 'Copied' : 'Copy'}
              </Button>
            )}
          </div>
        }
      />

      <CardContent>
        {sourceCode ? (
          <div className="code-editor-panel overflow-hidden">
            <div className="bg-[var(--surface-code-header)] px-3.5 py-2 border-b border-[var(--border-subtle)] flex items-center justify-between text-xs text-[var(--text-secondary)]">
              <span className="font-mono text-xs text-[var(--text-primary)] flex items-center gap-1.5 truncate">
                <FileCode className="w-3.5 h-3.5 text-[var(--success-strong)]" />
                <span>{affectedFile}</span>
              </span>
              <span className="text-[10px] font-sans font-medium text-[var(--text-secondary)] uppercase tracking-wider">
                Clean Baseline Code
              </span>
            </div>

            <div className="max-h-72 overflow-y-auto overflow-x-auto p-2 font-mono text-xs leading-relaxed">
              <table className="w-full border-collapse">
                <tbody>
                  {displayedLines.map((line, idx) => {
                    const lineNum = idx + 1;
                    const isTargetFunction =
                      affectedFunction &&
                      (line.includes(`def ${affectedFunction}`) ||
                        line.includes(`${affectedFunction}(`));

                    return (
                      <tr
                        key={idx}
                        className={
                          isTargetFunction
                            ? 'bg-[var(--accent-soft)] text-[var(--text-primary)] font-medium'
                            : 'hover:bg-[var(--surface-hover)]/60'
                        }
                      >
                        <td className="w-10 pr-3 text-right text-[var(--text-muted)] select-none text-[11px] border-r border-[var(--border-subtle)] font-mono tabular-nums">
                          {lineNum}
                        </td>
                        <td className="pl-3 whitespace-pre text-[var(--text-primary)]">
                          {line || ' '}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        ) : (
          <div className="surface-card-subtle p-4 font-mono text-xs text-[var(--text-primary)] whitespace-pre-wrap leading-relaxed">
            {step3?.detail || 'Analyzing AST code context...'}
          </div>
        )}
      </CardContent>
    </Card>
  );
};

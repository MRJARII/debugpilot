import React from 'react';
import { Sparkles, Target } from 'lucide-react';
import { Card, CardHeader, CardContent } from './ui/Card';
import { Badge } from './ui/Badge';

const parseEvidenceItems = (evidence) => {
  if (!evidence) return [];
  if (Array.isArray(evidence)) {
    return evidence.map((item) => String(item).trim()).filter(Boolean);
  }
  return String(evidence)
    .split(/\n|(?<=\.)\s+/)
    .map((item) => item.trim())
    .filter(Boolean);
};

export const RootCauseCard = ({ hypotheses = [] }) => {
  const primaryHypothesis = hypotheses[0];

  if (!primaryHypothesis) {
    return (
      <Card variant="primary">
        <CardHeader
          title="Root Cause &amp; AI Hypothesis"
          subtitle="Autonomous defect localization"
          icon={Sparkles}
          badge={<Badge variant="idle">Pending Diagnosis</Badge>}
        />
        <CardContent>
          <div className="py-8 text-center text-[var(--text-secondary)] text-xs font-sans">
            Root cause hypothesis will be synthesized by the AI agent during the investigation cycle.
          </div>
        </CardContent>
      </Card>
    );
  }

  const confidencePercent = Math.round((primaryHypothesis.confidence || 0) * 100);
  const evidenceItems = parseEvidenceItems(primaryHypothesis.evidence);

  return (
    <Card variant="primary">
      <CardHeader
        title="Root Cause Hypothesis"
        subtitle="AI reasoning grounded in runtime telemetry"
        icon={Sparkles}
        badge={
          <Badge
            variant={confidencePercent >= 80 ? 'verified' : 'warning'}
            size="xs"
            showDot
          >
            {confidencePercent}% Confidence
          </Badge>
        }
      />

      <CardContent className="space-y-4">
        {/* Hypothesis Statement */}
        <div className="border-l-2 border-emerald-500/60 pl-3.5 py-0.5 space-y-1">
          <div className="flex items-center gap-1.5 text-[13.5px] font-semibold text-[var(--text-primary)]">
            <Target className="w-3.5 h-3.5 text-[var(--success-strong)] shrink-0" />
            <span>{primaryHypothesis.title}</span>
          </div>
          <p className="text-[13px] text-[var(--text-secondary)] leading-relaxed font-sans">
            {primaryHypothesis.description}
          </p>
        </div>

        {/* Target Localization Meta */}
        <div className="bg-[var(--surface-code-header)] border border-[var(--border-subtle)] rounded grid grid-cols-1 sm:grid-cols-2 divide-y sm:divide-y-0 sm:divide-x divide-[var(--border-subtle)] text-xs">
          <div className="p-3">
            <span className="text-xs font-sans font-medium text-[var(--text-muted)] block">
              Culpable File
            </span>
            <span className="font-mono text-xs font-medium text-[var(--success-strong)] mt-1 block truncate">
              {primaryHypothesis.affected_file || 'N/A'}
            </span>
          </div>
          <div className="p-3">
            <span className="text-xs font-sans font-medium text-[var(--text-muted)] block">
              Target Scope
            </span>
            <span className="font-mono text-xs font-medium text-[var(--text-primary)] mt-1 block truncate">
              {primaryHypothesis.affected_function || 'Top-level scope'}
            </span>
          </div>
        </div>

        {/* Evidence & Telemetry Findings */}
        <div className="space-y-2 pt-1">
          <span className="text-xs font-sans font-medium text-[var(--text-secondary)] block">
            Grounding Evidence
          </span>

          {evidenceItems.length > 0 ? (
            <ul className="space-y-1.5">
              {evidenceItems.map((item, idx) => (
                <li
                  key={idx}
                  className="flex items-start gap-2.5 text-[13px] text-[var(--text-primary)] leading-relaxed"
                >
                  <span className="w-1 h-1 rounded-full bg-[#606775] shrink-0 mt-2" />
                  <span className="font-sans">{item}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-[13px] text-[var(--text-secondary)] font-sans">
              No specific grounding points captured for this hypothesis.
            </p>
          )}
        </div>
      </CardContent>
    </Card>
  );
};

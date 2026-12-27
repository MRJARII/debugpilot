import React from 'react';
import { FileText, ArrowLeft } from 'lucide-react';
import { Link } from 'react-router-dom';
import { Card, CardHeader, CardContent } from '../components/ui/Card';
import { Button } from '../components/ui/Button';

export const TermsPage = () => {
  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-base sm:text-lg font-semibold text-[var(--text-primary)] tracking-tight font-sans">
            Terms of Service
          </h1>
          <p className="text-xs font-sans text-[var(--text-secondary)] mt-0.5">
            Effective Date: November 30, 2026 • Version 1.0.0
          </p>
        </div>
        <Link to="/">
          <Button variant="ghost" size="sm" icon={ArrowLeft}>
            Back to Dashboard
          </Button>
        </Link>
      </div>

      <Card variant="primary">
        <CardHeader
          title="Operational Terms &amp; Conditions"
          subtitle="Developer agreements for autonomous code repair"
          icon={FileText}
        />
        <CardContent className="space-y-5 text-xs text-[var(--text-secondary)] leading-relaxed font-sans">
          <section className="space-y-1.5">
            <h2 className="text-xs font-semibold text-[var(--text-primary)] tracking-tight font-sans">
              1. Permitted Use
            </h2>
            <p>
              DebugPilot is designed for development, testing, and debugging workflows. Users may inspect
              local repositories, run automated verification test suites, and generate AST-validated patches.
            </p>
          </section>

          <section className="space-y-1.5">
            <h2 className="text-xs font-semibold text-[var(--text-primary)] tracking-tight font-sans">
              2. Code Modification &amp; Verification
            </h2>
            <p>
              DebugPilot writes code patches locally when the user clicks "Approve &amp; Apply Patch".
              Developers are advised to review all diffs in the Patch Review viewer and ensure all git working
              trees are clean prior to applying fixes to production branches.
            </p>
          </section>

          <section className="space-y-1.5">
            <h2 className="text-xs font-semibold text-[var(--text-primary)] tracking-tight font-sans">
              3. Automated Rollback Safeguard
            </h2>
            <p>
              DebugPilot enforces automatic rollback if an applied candidate patch fails its verification
              pytest suite, safeguarding repository integrity against broken intermediate states.
            </p>
          </section>
        </CardContent>
      </Card>
    </div>
  );
};

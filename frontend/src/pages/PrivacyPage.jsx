import React from 'react';
import { Shield, ArrowLeft } from 'lucide-react';
import { Link } from 'react-router-dom';
import { Card, CardHeader, CardContent } from '../components/ui/Card';
import { Button } from '../components/ui/Button';

export const PrivacyPage = () => {
  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-base sm:text-lg font-semibold text-[var(--text-primary)] tracking-tight font-sans">
            Privacy Policy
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
          title="Data Protection &amp; Governance"
          subtitle="How DebugPilot handles telemetry, stack traces, and source code"
          icon={Shield}
        />
        <CardContent className="space-y-5 text-xs text-[var(--text-secondary)] leading-relaxed font-sans">
          <section className="space-y-1.5">
            <h2 className="text-xs font-semibold text-[var(--text-primary)] tracking-tight font-sans">
              1. Local Execution &amp; Sandbox Safety
            </h2>
            <p>
              DebugPilot operates directly within the local developer environment. All candidate patches,
              file backups, session states, and pytest results are persisted in a local database without
              transmitting entire repositories to third-party cloud infrastructure.
            </p>
          </section>

          <section className="space-y-1.5">
            <h2 className="text-xs font-semibold text-[var(--text-primary)] tracking-tight font-sans">
              2. Language Model Telemetry
            </h2>
            <p>
              When autonomous debugging is triggered with Gemini API integration, only the minimal culpable
              code context, exception stack trace, and pytest failure logs are transmitted to the API endpoint
              solely to formulate hypotheses and synthesize code fixes.
            </p>
          </section>

          <section className="space-y-1.5">
            <h2 className="text-xs font-semibold text-[var(--text-primary)] tracking-tight font-sans">
              3. Credential Security
            </h2>
            <p>
              API keys and environment secrets remain strictly in local `.env` configuration files and
              are never written to database records or exposed in frontend client bundles.
            </p>
          </section>
        </CardContent>
      </Card>
    </div>
  );
};

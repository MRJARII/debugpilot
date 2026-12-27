import React from 'react';
import { AlertCircle, RefreshCw } from 'lucide-react';
import { Button } from './ui/Button';

export const ErrorBanner = ({ message, onRetry }) => {
  if (!message) return null;

  return (
    <div className="status-failed border rounded-md p-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
      <div className="flex items-start gap-2.5 text-[13px]">
        <AlertCircle className="w-4 h-4 text-[var(--error-strong)] shrink-0 mt-0.5" />
        <span className="leading-relaxed font-sans">{message}</span>
      </div>
      {onRetry && (
        <Button
          variant="destructive"
          size="xs"
          icon={RefreshCw}
          onClick={onRetry}
          className="shrink-0"
        >
          Retry Connection
        </Button>
      )}
    </div>
  );
};

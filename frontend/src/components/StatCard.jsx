import React from 'react';

export const StatCard = ({
  title,
  value,
  subtext,
  icon: Icon,
  highlight = false,
  badgeText,
  variant = 'default',
}) => {
  const isPositive = highlight || variant === 'success';

  return (
    <div className="bg-[var(--surface-primary)] border border-[var(--border-subtle)] rounded-md p-4">
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-sans font-medium text-[var(--text-secondary)]">
          {title}
        </span>
        {Icon ? (
          <Icon className={`w-4 h-4 ${isPositive ? 'text-[var(--success-strong)]' : 'text-[var(--text-muted)]'}`} />
        ) : badgeText ? (
          <span className="text-[11px] font-sans font-medium px-1.5 py-0.5 rounded status-verified border">
            {badgeText}
          </span>
        ) : null}
      </div>

      <div className="mt-2 flex items-baseline gap-2">
        <span
          className={`text-2xl font-semibold tracking-tight font-sans tabular-nums ${
            isPositive ? 'text-[var(--success-strong)]' : 'text-[var(--text-primary)]'
          }`}
        >
          {value}
        </span>
      </div>

      {subtext && (
        <p className="text-xs text-[var(--text-muted)] mt-1 font-sans">
          {subtext}
        </p>
      )}
    </div>
  );
};

import React from 'react';

const VARIANT_MAP = {
  verified: {
    classes: 'status-verified',
    dotColor: 'var(--success-dot)',
  },
  failed: {
    classes: 'status-failed',
    dotColor: 'var(--error-dot)',
  },
  investigating: {
    classes: 'status-warning',
    dotColor: 'var(--warning-dot)',
    pulse: true,
  },
  patch_generated: {
    classes: 'status-info',
    dotColor: 'var(--info-dot)',
  },
  applied: {
    classes: 'status-info',
    dotColor: 'var(--info-dot)',
  },
  idle: {
    classes: 'status-neutral',
    dotColor: 'var(--text-muted)',
  },
  warning: {
    classes: 'status-warning',
    dotColor: 'var(--warning-dot)',
  },
  accent: {
    classes: 'status-accent',
    dotColor: 'var(--accent-primary)',
  },
  neutral: {
    classes: 'status-neutral',
    dotColor: 'var(--text-secondary)',
  },
};

export const Badge = ({
  children,
  variant = 'neutral',
  size = 'sm',
  showDot = false,
  mono = false,
  className = '',
}) => {
  const normVariant = variant.toLowerCase().replace(/\s+/g, '_');
  const style = VARIANT_MAP[normVariant] || VARIANT_MAP.neutral;

  const sizeClasses =
    size === 'xs'
      ? 'text-[11px] px-1.5 py-0.5'
      : size === 'md'
      ? 'text-xs px-2.5 py-1'
      : 'text-[11.5px] px-2 py-0.5';

  const fontClass = mono ? 'font-mono' : 'font-sans font-medium';

  return (
    <span
      className={`inline-flex items-center gap-1.5 ${fontClass} rounded border leading-none ${style.classes} ${sizeClasses} ${className}`}
    >
      {showDot && (
        <span
          className={`w-1.5 h-1.5 rounded-full shrink-0 ${style.pulse ? 'animate-pulse-subtle' : ''}`}
          style={{ backgroundColor: style.dotColor }}
        />
      )}
      {children}
    </span>
  );
};

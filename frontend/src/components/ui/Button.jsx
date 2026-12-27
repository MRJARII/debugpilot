import React from 'react';
import { Loader2 } from 'lucide-react';

export const Button = ({
  children,
  variant = 'secondary',
  size = 'sm',
  icon: Icon,
  iconRight: IconRight,
  loading = false,
  disabled = false,
  className = '',
  onClick,
  type = 'button',
  title,
}) => {
  const base =
    'inline-flex items-center justify-center font-sans font-medium transition-colors select-none focus:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent-primary)]/40 disabled:opacity-45 disabled:cursor-not-allowed cursor-pointer rounded-md';

  const variants = {
    primary:
      'bg-[var(--accent-primary)] hover:bg-[var(--accent-hover)] text-[var(--accent-fg)] font-medium',
    secondary:
      'bg-[var(--surface-secondary)] hover:bg-[var(--surface-hover)] text-[var(--text-primary)] border border-[var(--border-strong)]',
    subtle:
      'bg-[var(--surface-primary)] hover:bg-[var(--surface-hover)] text-[var(--text-secondary)] hover:text-[var(--text-primary)] border border-[var(--border-subtle)]',
    destructive:
      'bg-[var(--error-bg)] hover:opacity-90 text-[var(--error-text)] border border-[var(--error-border)]',
    ghost:
      'hover:bg-[var(--surface-hover)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]',
    outline:
      'border border-[var(--border-strong)] hover:border-[var(--text-muted)] text-[var(--text-secondary)] hover:text-[var(--text-primary)] bg-transparent',
  };

  const sizes = {
    xs: 'text-xs px-2.5 py-1 gap-1.5',
    sm: 'text-[13px] px-3 py-1.5 gap-1.5',
    md: 'text-[13px] px-3.5 py-2 gap-2',
    lg: 'text-sm px-4 py-2.5 gap-2',
  };

  return (
    <button
      type={type}
      onClick={onClick}
      disabled={disabled || loading}
      title={title}
      className={`${base} ${variants[variant] || variants.secondary} ${sizes[size] || sizes.sm} ${className}`}
    >
      {loading ? (
        <Loader2 className="w-3.5 h-3.5 animate-spin" />
      ) : Icon ? (
        <Icon className="w-3.5 h-3.5 shrink-0" />
      ) : null}
      <span>{children}</span>
      {IconRight && !loading && <IconRight className="w-3.5 h-3.5 shrink-0" />}
    </button>
  );
};

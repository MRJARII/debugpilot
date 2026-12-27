import React from 'react';

export const Card = ({
  children,
  className = '',
  variant = 'primary',
}) => {
  const bgClasses = {
    primary: 'bg-[var(--surface-primary)] border-[var(--border-subtle)]',
    secondary: 'bg-[var(--surface-secondary)] border-[var(--border-subtle)]',
    elevated: 'bg-[var(--surface-elevated)] border-[var(--border-strong)]',
    flat: 'bg-[var(--bg-canvas)] border-[var(--border-subtle)]',
  };

  return (
    <div
      className={`rounded-md border ${bgClasses[variant] || bgClasses.primary} ${className}`}
    >
      {children}
    </div>
  );
};

export const CardHeader = ({
  title,
  subtitle,
  icon: Icon,
  badge,
  actions,
  className = '',
}) => {
  return (
    <div
      className={`px-4 py-3 border-b border-[var(--border-subtle)] flex flex-wrap items-center justify-between gap-2.5 ${className}`}
    >
      <div className="flex items-start gap-2.5 min-w-0">
        {Icon && (
          <Icon className="w-4 h-4 text-[var(--text-secondary)] shrink-0 mt-0.5" />
        )}
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <h3 className="font-sans font-semibold text-[13.5px] text-[var(--text-primary)] truncate">
              {title}
            </h3>
            {badge}
          </div>
          {subtitle && (
            <p className="text-xs text-[var(--text-secondary)] mt-0.5 truncate">
              {subtitle}
            </p>
          )}
        </div>
      </div>
      {actions && <div className="flex items-center gap-2">{actions}</div>}
    </div>
  );
};

export const CardContent = ({ children, className = '' }) => {
  return <div className={`p-4 ${className}`}>{children}</div>;
};

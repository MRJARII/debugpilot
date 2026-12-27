import React from 'react';

export const Tabs = ({
  tabs = [],
  activeTab,
  onChange,
  className = '',
  size = 'sm',
}) => {
  return (
    <div
      className={`inline-flex items-center p-0.5 bg-[var(--surface-secondary)] border border-[var(--border-subtle)] rounded-md ${className}`}
    >
      {tabs.map((tab) => {
        const isActive = activeTab === tab.id;
        const Icon = tab.icon;

        return (
          <button
            key={tab.id}
            type="button"
            onClick={() => onChange(tab.id)}
            className={`flex items-center gap-1.5 font-sans font-medium transition-colors select-none rounded cursor-pointer ${
              size === 'xs'
                ? 'px-2 py-1 text-xs'
                : 'px-2.5 py-1 text-[12.5px]'
            } ${
              isActive
                ? 'bg-[var(--surface-elevated)] text-[var(--text-primary)] border border-[var(--border-strong)]'
                : 'text-[var(--text-secondary)] hover:text-[var(--text-primary)] border border-transparent'
            }`}
          >
            {Icon && (
              <Icon
                className={`w-3.5 h-3.5 shrink-0 ${
                  isActive ? 'text-[var(--accent-text)]' : ''
                }`}
              />
            )}
            <span>{tab.label}</span>
            {tab.badge !== undefined && (
              <span
                className={`ml-0.5 px-1.5 py-0.5 rounded text-[11px] font-mono tabular-nums leading-none ${
                  isActive
                    ? 'bg-[var(--accent-soft)] text-[var(--accent-text)]'
                    : 'bg-[var(--surface-primary)] text-[var(--text-muted)]'
                }`}
              >
                {tab.badge}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
};

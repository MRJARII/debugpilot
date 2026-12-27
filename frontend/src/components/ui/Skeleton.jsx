import React from 'react';

export const Skeleton = ({ className = '' }) => {
  return (
    <div
      className={`animate-pulse rounded bg-[var(--surface-secondary)] ${className}`}
    />
  );
};

export const TableSkeleton = ({ rows = 4, cols = 4 }) => {
  return (
    <div className="space-y-3 p-4">
      <div className="flex items-center gap-4 border-b border-[var(--border-subtle)] pb-3">
        {Array.from({ length: cols }).map((_, i) => (
          <Skeleton key={i} className="h-3 w-24" />
        ))}
      </div>
      {Array.from({ length: rows }).map((_, r) => (
        <div key={r} className="flex items-center gap-4 py-2">
          {Array.from({ length: cols }).map((_, c) => (
            <Skeleton
              key={c}
              className={`h-4 ${c === 0 ? 'w-28' : c === 1 ? 'w-48' : 'w-20'}`}
            />
          ))}
        </div>
      ))}
    </div>
  );
};

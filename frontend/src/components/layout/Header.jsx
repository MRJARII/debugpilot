import React from 'react';
import { useLocation, Link } from 'react-router-dom';
import { ChevronRight, Menu, ShieldCheck, Sparkles, Sun, Moon, Monitor } from 'lucide-react';
import { useTheme } from '../../context/themeContext';

const THEME_OPTIONS = [
  { id: 'light', label: 'Light (Warm Ivory)', icon: Sun },
  { id: 'dark', label: 'Dark', icon: Moon },
  { id: 'system', label: 'System', icon: Monitor },
];

export const Header = ({ onToggleMobileSidebar }) => {
  const location = useLocation();
  const path = location.pathname;
  const { theme, setTheme } = useTheme();

  const getBreadcrumbs = () => {
    const parts = [{ label: 'DebugPilot', to: '/' }];

    if (path === '/') {
      parts.push({ label: 'Dashboard', to: '/' });
    } else if (path.startsWith('/projects')) {
      parts.push({ label: 'Projects', to: '/projects' });
    } else if (path.startsWith('/issues')) {
      parts.push({ label: 'Issues', to: '/issues' });
    } else if (path.startsWith('/debug')) {
      const sessionId = path.split('/')[2];
      parts.push({ label: 'Workspace', to: '/debug' });
      if (sessionId) {
        parts.push({ label: sessionId, to: path, isMono: true });
      }
    } else if (path.startsWith('/history')) {
      parts.push({ label: 'Audit History', to: '/history' });
    } else if (path.startsWith('/privacy')) {
      parts.push({ label: 'Privacy Policy', to: '/privacy' });
    } else if (path.startsWith('/terms')) {
      parts.push({ label: 'Terms of Service', to: '/terms' });
    }

    return parts;
  };

  const breadcrumbs = getBreadcrumbs();

  return (
    <header
      className="h-14 border-b border-[var(--border-subtle)] backdrop-blur-sm sticky top-0 z-20 px-4 sm:px-6 flex items-center justify-between gap-4 shrink-0"
      style={{ backgroundColor: 'var(--bg-header)' }}
    >
      <div className="flex items-center gap-3 min-w-0">
        <button
          onClick={onToggleMobileSidebar}
          className="lg:hidden p-1.5 rounded-md text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:bg-[var(--surface-hover)] transition-colors cursor-pointer"
          title="Toggle Navigation Menu"
        >
          <Menu className="w-4 h-4" />
        </button>

        {/* Breadcrumb Trail */}
        <nav className="flex items-center gap-1.5 text-[12.5px] text-[var(--text-secondary)] min-w-0">
          {breadcrumbs.map((crumb, idx) => {
            const isLast = idx === breadcrumbs.length - 1;
            return (
              <React.Fragment key={crumb.label}>
                {idx > 0 && (
                  <ChevronRight className="w-3.5 h-3.5 text-[var(--text-muted)] shrink-0" />
                )}
                {isLast ? (
                  <span
                    className={`font-medium text-[var(--text-primary)] truncate ${
                      crumb.isMono ? 'font-mono text-xs text-[var(--accent-text)]' : ''
                    }`}
                  >
                    {crumb.label}
                  </span>
                ) : (
                  <Link
                    to={crumb.to}
                    className="hover:text-[var(--text-primary)] transition-colors truncate"
                  >
                    {crumb.label}
                  </Link>
                )}
              </React.Fragment>
            );
          })}
        </nav>
      </div>

      {/* Header Actions, Theme Switcher & Telemetry Status */}
      <div className="flex items-center gap-2 shrink-0">
        {/* Theme Switcher */}
        <div
          className="inline-flex items-center p-0.5 rounded-md bg-[var(--surface-secondary)] border border-[var(--border-subtle)]"
          role="group"
          aria-label="Appearance theme"
        >
          {THEME_OPTIONS.map((opt) => {
            const Icon = opt.icon;
            const isActive = theme === opt.id;
            return (
              <button
                key={opt.id}
                type="button"
                onClick={() => setTheme(opt.id)}
                title={opt.label}
                aria-label={opt.label}
                aria-pressed={isActive}
                className={`p-1.5 rounded transition-colors cursor-pointer ${
                  isActive
                    ? 'bg-[var(--surface-elevated)] text-[var(--accent-text)] border border-[var(--border-strong)]'
                    : 'text-[var(--text-muted)] hover:text-[var(--text-primary)] border border-transparent'
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
              </button>
            );
          })}
        </div>

        <div className="hidden md:flex items-center gap-2 text-xs font-sans text-[var(--text-secondary)] bg-[var(--surface-primary)] px-2.5 py-1 rounded border border-[var(--border-subtle)]">
          <ShieldCheck className="w-3.5 h-3.5 text-[var(--success-strong)]" />
          <span>AST Sandbox</span>
        </div>

        <Link
          to="/debug"
          aria-label="Open Debug Workspace"
          title="Open Debug Workspace"
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-[12.5px] font-sans font-medium bg-[var(--surface-primary)] hover:bg-[var(--surface-hover)] text-[var(--text-primary)] border border-[var(--border-strong)] transition-colors"
        >
          <Sparkles className="w-3.5 h-3.5 text-[var(--accent-text)]" />
          <span className="hidden sm:inline">Open Workspace</span>
        </Link>
      </div>
    </header>
  );
};

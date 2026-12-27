import React, { useState, useEffect } from 'react';
import { NavLink, Link, useLocation } from 'react-router-dom';
import {
  LayoutDashboard,
  FolderGit2,
  Bug,
  Terminal,
  Clock,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react';
import { getHealth } from '../../api/client';

export const Sidebar = ({ isCollapsed, onToggleCollapse }) => {
  const location = useLocation();
  const [runtimeState, setRuntimeState] = useState({
    status: 'checking',
    label: 'Checking...',
    dotClass: 'bg-zinc-500',
    textClass: 'text-zinc-400',
    tooltip: 'Checking backend status...',
    model: null,
  });

  useEffect(() => {
    let active = true;
    getHealth()
      .then((data) => {
        if (!active) return;
        if (data.gemini_available) {
          setRuntimeState({
            status: 'live',
            label: data.gemini_model ? `Live ${data.gemini_model}` : 'Live Gemini Active',
            dotClass: 'bg-[var(--success-dot)] animate-pulse-subtle',
            textClass: 'text-[var(--success-strong)]',
            tooltip: data.status_details || 'Verified connection to Google GenAI API',
            model: data.gemini_model,
          });
        } else {
          setRuntimeState({
            status: 'fallback',
            label: 'Deterministic Fallback',
            dotClass: 'bg-[var(--warning-dot)]',
            textClass: 'text-[var(--warning-strong)]',
            tooltip: data.status_details || 'Running deterministic autonomous fallback',
            model: null,
          });
        }
      })
      .catch(() => {
        if (!active) return;
        setRuntimeState({
          status: 'offline',
          label: 'API Offline',
          dotClass: 'bg-[var(--error-dot)]',
          textClass: 'text-[var(--error-strong)]',
          tooltip: 'Backend server unreachable at /api',
          model: null,
        });
      });

    return () => {
      active = false;
    };
  }, []);

  const navItems = [
    { label: 'Dashboard', path: '/', icon: LayoutDashboard },
    { label: 'Projects', path: '/projects', icon: FolderGit2 },
    { label: 'Issues', path: '/issues', icon: Bug },
    {
      label: 'Debug Workspace',
      path: '/debug',
      icon: Terminal,
      matchPrefix: '/debug',
    },
    { label: 'History', path: '/history', icon: Clock },
  ];

  return (
    <aside
      className={`relative flex flex-col shrink-0 bg-[var(--bg-sidebar)] border-r border-[var(--border-subtle)] transition-all duration-200 select-none z-30 ${
        isCollapsed ? 'w-16' : 'w-60'
      }`}
    >
      {/* Brand Header */}
      <div className="h-14 px-3.5 flex items-center justify-between border-b border-[var(--border-subtle)]">
        <Link
          to="/"
          className={`flex items-center gap-2.5 overflow-hidden transition-all ${
            isCollapsed ? 'justify-center w-full' : ''
          }`}
          title="DebugPilot Home"
        >
          <div className="w-7 h-7 rounded bg-[var(--surface-elevated)] border border-[var(--border-strong)] flex items-center justify-center text-[var(--accent-text)] shrink-0">
            <Terminal className="w-3.5 h-3.5 stroke-[2.2]" />
          </div>
          {!isCollapsed && (
            <div className="flex items-center gap-1.5 leading-none">
              <span className="font-semibold text-[14px] text-[var(--text-primary)] tracking-tight">
                DebugPilot
              </span>
              <span className="text-[10.5px] font-mono text-[var(--text-secondary)] bg-[var(--surface-primary)] px-1.5 py-0.5 rounded border border-[var(--border-subtle)]">
                AI
              </span>
            </div>
          )}
        </Link>
        {!isCollapsed && (
          <button
            onClick={onToggleCollapse}
            className="w-6 h-6 rounded flex items-center justify-center text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:bg-[var(--surface-hover)] transition-colors cursor-pointer"
            title="Collapse Sidebar"
          >
            <ChevronLeft className="w-3.5 h-3.5" />
          </button>
        )}
      </div>

      {/* Navigation Links */}
      <div className="flex-1 overflow-hidden px-2.5 py-3.5 space-y-4">
        <div>
          {!isCollapsed && (
            <div className="px-2 pb-1.5 text-[11px] font-sans font-medium text-[var(--text-muted)]">
              Navigation
            </div>
          )}
          <nav className="space-y-0.5">
            {navItems.map((item) => {
              const Icon = item.icon;
              const isActive = item.matchPrefix
                ? location.pathname.startsWith(item.matchPrefix)
                : location.pathname === item.path;

              return (
                <NavLink
                  key={item.path}
                  to={item.path}
                  title={isCollapsed ? item.label : undefined}
                  className={`flex items-center gap-2.5 px-2.5 py-1.5 rounded-md text-[13px] font-sans transition-colors group ${
                    isActive
                      ? 'bg-[var(--surface-elevated)] text-[var(--text-primary)] font-medium border border-[var(--border-subtle)]'
                      : 'text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:bg-[var(--surface-hover)] border border-transparent'
                  } ${isCollapsed ? 'justify-center px-0' : ''}`}
                >
                  <Icon
                    className={`w-4 h-4 shrink-0 transition-colors ${
                      isActive
                        ? 'text-[var(--accent-text)]'
                        : 'text-[var(--text-muted)] group-hover:text-[var(--text-secondary)]'
                    }`}
                  />
                  {!isCollapsed && <span className="truncate">{item.label}</span>}
                </NavLink>
              );
            })}
          </nav>
        </div>
      </div>

      {/* Collapse Toggle for Collapsed View */}
      {isCollapsed && (
        <div className="p-2 border-t border-[var(--border-subtle)] flex justify-center">
          <button
            onClick={onToggleCollapse}
            className="w-7 h-7 rounded bg-[var(--surface-elevated)] border border-[var(--border-strong)] flex items-center justify-center text-[var(--text-secondary)] hover:text-[var(--text-primary)] transition-colors cursor-pointer"
            title="Expand Sidebar"
          >
            <ChevronRight className="w-3.5 h-3.5" />
          </button>
        </div>
      )}

      {/* Footer / Runtime Status */}
      <div className="p-2.5 border-t border-[var(--border-subtle)] bg-[var(--bg-sidebar)] space-y-2">
        <div
          className={`flex items-center gap-2 px-2.5 py-2 rounded bg-[var(--surface-primary)] border border-[var(--border-subtle)] cursor-help ${
            isCollapsed ? 'justify-center p-1.5' : ''
          }`}
          title={runtimeState.tooltip}
        >
          <span
            className={`w-2 h-2 rounded-full shrink-0 ${runtimeState.dotClass}`}
          />
          {!isCollapsed && (
            <div className="min-w-0 flex-1">
              <div className="text-[11px] font-sans font-medium text-[var(--text-muted)] leading-none">
                Agent Engine
              </div>
              <div
                className={`text-[11.5px] font-mono truncate mt-1 ${runtimeState.textClass}`}
              >
                {runtimeState.label}
              </div>
            </div>
          )}
        </div>

        {!isCollapsed && (
          <div className="px-1 flex items-center justify-between text-[11px] text-[var(--text-muted)] font-sans">
            <Link to="/privacy" className="hover:text-[var(--text-primary)] transition-colors">
              Privacy
            </Link>
            <span>&middot;</span>
            <Link to="/terms" className="hover:text-[var(--text-primary)] transition-colors">
              Terms
            </Link>
            <span>&middot;</span>
            <span className="font-mono text-[10.5px]">v1.0.0</span>
          </div>
        )}
      </div>
    </aside>
  );
};

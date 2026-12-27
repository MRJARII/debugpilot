import React, { useEffect, useState } from 'react';
import { NavLink, Link } from 'react-router-dom';
import { getHealth } from '../api/client';

export const Navbar = () => {
  const [runtimeState, setRuntimeState] = useState({
    status: 'checking',
    label: 'Checking...',
    badgeColor: 'text-zinc-400',
    dotColor: 'bg-zinc-500',
    tooltip: 'Checking backend status...',
  });

  useEffect(() => {
    getHealth()
      .then((data) => {
        if (data.gemini_available) {
          setRuntimeState({
            status: 'live',
            label: data.gemini_model ? `Live Gemini (${data.gemini_model})` : 'Live Gemini Active',
            badgeColor: 'text-emerald-400',
            dotColor: 'bg-emerald-400 animate-pulse',
            tooltip: data.status_details || 'Verified live connection to Google GenAI API',
          });
        } else {
          setRuntimeState({
            status: 'fallback',
            label: 'Deterministic Fallback',
            badgeColor: 'text-amber-400',
            dotColor: 'bg-amber-400',
            tooltip: data.status_details || 'Safe deterministic fallback mode active',
          });
        }
      })
      .catch(() => {
        setRuntimeState({
          status: 'offline',
          label: 'API Offline',
          badgeColor: 'text-rose-400',
          dotColor: 'bg-rose-500',
          tooltip: 'Backend server unreachable at /api',
        });
      });
  }, []);

  const navItems = [
    { label: 'Dashboard', path: '/' },
    { label: 'Projects', path: '/projects' },
    { label: 'Issues', path: '/issues' },
    { label: 'Debug Workspace', path: '/debug' },
    { label: 'History', path: '/history' },
  ];

  return (
    <header className="bg-[#0b101b] border-b border-zinc-800 sticky top-0 z-50">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-2.5 flex items-center justify-between">
        {/* Brand */}
        <Link to="/" className="flex items-center space-x-2.5 group">
          <div className="w-7 h-7 rounded bg-zinc-900 border border-zinc-700 flex items-center justify-center text-emerald-400 group-hover:border-emerald-500 transition-colors">
            <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10 20l4-16m4 4l4 4-4 4M6 16l-4-4 4-4" />
            </svg>
          </div>
          <div className="flex items-center space-x-2">
            <span className="font-bold text-sm tracking-tight text-white font-sans">DebugPilot</span>
            <span className="text-[10px] text-zinc-400 font-mono bg-zinc-900 px-1.5 py-0.5 rounded border border-zinc-800">
              v1.0
            </span>
          </div>
        </Link>

        {/* Navigation Tabs */}
        <nav className="flex items-center space-x-1 sm:space-x-1.5">
          {navItems.map((item) => (
            <NavLink
              key={item.path}
              to={item.path}
              className={({ isActive }) =>
                `px-3 py-1.5 rounded text-xs font-sans font-medium transition-colors ${
                  isActive
                    ? 'bg-zinc-800 text-emerald-400 font-semibold border border-zinc-700'
                    : 'text-zinc-400 hover:text-zinc-200 hover:bg-zinc-850'
                }`
              }
            >
              {item.label}
            </NavLink>
          ))}
        </nav>

        {/* Runtime Model Status */}
        <div
          className="hidden sm:flex items-center space-x-2 text-xs font-mono bg-zinc-900 border border-zinc-800 px-2.5 py-1 rounded"
          title={runtimeState.tooltip}
        >
          <span className={`w-1.5 h-1.5 rounded-full ${runtimeState.dotColor}`}></span>
          <span className="text-zinc-400 text-[11px]">Runtime:</span>
          <span className={`font-semibold text-[11px] ${runtimeState.badgeColor}`}>
            {runtimeState.label}
          </span>
        </div>
      </div>
    </header>
  );
};

import React from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { Shield, LayoutDashboard, ScrollText, LogOut } from 'lucide-react';
import { useAuthStore } from '../store/authStore';
import { clsx } from 'clsx';

const navLinks = [
  { href: '/', label: 'Dashboard', icon: LayoutDashboard },
  { href: '/audit', label: 'Audit Log', icon: ScrollText },
];

/** Top navigation bar — shown on all authenticated pages. */
export function Navbar() {
  const location = useLocation();
  const navigate = useNavigate();
  const { username, logout } = useAuthStore();

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  return (
    <header className="sticky top-0 z-50 border-b border-border-subtle bg-surface/80 backdrop-blur-md">
      <div className="max-w-7xl mx-auto px-4 h-14 flex items-center gap-6">
        {/* Brand */}
        <Link to="/" className="flex items-center gap-2 shrink-0">
          <Shield className="text-accent-cyan" size={20} />
          <span className="font-mono font-semibold text-white tracking-tight">Chronoscope</span>
        </Link>

        {/* Nav links */}
        <nav className="flex items-center gap-1 flex-1">
          {navLinks.map(({ href, label, icon: Icon }) => (
            <Link
              key={href}
              to={href}
              className={clsx(
                'flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-sm transition-colors duration-150',
                location.pathname === href
                  ? 'bg-surface-overlay text-white'
                  : 'text-gray-400 hover:text-white hover:bg-surface-overlay',
              )}
            >
              <Icon size={14} />
              {label}
            </Link>
          ))}
        </nav>

        {/* User + logout */}
        <div className="flex items-center gap-3 shrink-0">
          <span className="text-xs text-gray-500 font-mono">{username}</span>
          <button
            onClick={handleLogout}
            className="btn-ghost text-gray-500 hover:text-accent-red"
            title="Log out"
            id="logout-btn"
          >
            <LogOut size={14} />
          </button>
        </div>
      </div>
    </header>
  );
}

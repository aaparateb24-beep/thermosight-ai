import React, { useState } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  LayoutDashboard,
  Cpu,
  PlusSquare,
  Upload,
  ScanEye,
  SlidersHorizontal,
  BarChart3,
  BrainCircuit,
  Database,
  FlaskConical,
  Gauge,
  AlertTriangle,
  Sparkles,
  GitCompare,
  MessageSquareCode,
  FileText,
  User,
  Settings,
  LogOut,
  Menu,
  X,
  Flame,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';

const NAV_GROUPS = [
  {
    label: 'Operations',
    items: [
      { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
      { to: '/equipment', label: 'Equipment', icon: Cpu },
      { to: '/inspections/new', label: 'New Inspection', icon: PlusSquare },
      { to: '/upload', label: 'Image Upload', icon: Upload },
    ],
  },
  {
    label: 'Vision & Analysis',
    items: [
      { to: '/workspace', label: 'Image Workspace', icon: ScanEye },
      { to: '/processing', label: 'Processing Lab', icon: SlidersHorizontal },
      { to: '/features', label: 'Feature Explorer', icon: BarChart3 },
      { to: '/comparisons', label: 'Comparison', icon: GitCompare },
    ],
  },
  {
    label: 'ML & Explainability',
    items: [
      { to: '/datasets', label: 'Datasets', icon: Database },
      { to: '/ml', label: 'Model Lab', icon: BrainCircuit },
      { to: '/experiments', label: 'Experiments', icon: FlaskConical },
      { to: '/evaluation', label: 'Evaluation', icon: Gauge },
      { to: '/anomaly', label: 'Anomaly Engine', icon: AlertTriangle },
      { to: '/explainability', label: 'Explainable AI', icon: Sparkles },
    ],
  },
  {
    label: 'Intelligence',
    items: [
      { to: '/assistant', label: 'AI Assistant', icon: MessageSquareCode },
      { to: '/reports', label: 'PDF Reports', icon: FileText },
      { to: '/profile', label: 'Profile', icon: User },
      { to: '/settings', label: 'Settings', icon: Settings },
    ],
  },
];

export const AppLayout: React.FC = () => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  return (
    <div className="min-h-screen flex bg-navy-950 text-slate-100">
      {/* Mobile overlay */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/60 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed lg:sticky top-0 left-0 z-40 h-screen w-60 bg-navy-900 border-r border-navy-600/70 flex flex-col transition-transform duration-200 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
        }`}
      >
        <div className="h-14 px-4 flex items-center justify-between border-b border-navy-600/70 shrink-0">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-md bg-cyan-600/20 border border-cyan-500/40 flex items-center justify-center text-cyan-400">
              <Flame className="w-4 h-4" />
            </div>
            <div>
              <div className="text-sm font-semibold tracking-tight text-slate-100 leading-none">
                ThermoSight <span className="text-cyan-400">AI</span>
              </div>
              <div className="text-[10px] text-slate-400 uppercase tracking-wider mt-0.5">
                Thermal Intelligence
              </div>
            </div>
          </div>
          <button
            className="lg:hidden text-slate-400 hover:text-slate-100"
            onClick={() => setSidebarOpen(false)}
            aria-label="Close sidebar"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto py-3 px-2.5 space-y-4">
          {NAV_GROUPS.map((group) => (
            <div key={group.label}>
              <div className="px-2.5 mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                {group.label}
              </div>
              <div className="space-y-0.5">
                {group.items.map(({ to, label, icon: Icon, end }) => (
                  <NavLink
                    key={to}
                    to={to}
                    end={end}
                    onClick={() => setSidebarOpen(false)}
                    className={({ isActive }) =>
                      `flex items-center gap-2.5 px-2.5 py-1.5 rounded-md text-xs font-medium transition-colors ${
                        isActive
                          ? 'bg-cyan-500/15 text-cyan-300 border border-cyan-500/30'
                          : 'text-slate-400 hover:text-slate-100 hover:bg-navy-800 border border-transparent'
                      }`
                    }
                  >
                    <Icon className="w-3.5 h-3.5 shrink-0" />
                    <span>{label}</span>
                  </NavLink>
                ))}
              </div>
            </div>
          ))}
        </nav>

        <div className="p-3 border-t border-navy-600/70 shrink-0">
          <div className="flex items-center justify-between gap-2">
            <div className="min-w-0">
              <div className="text-xs font-medium text-slate-200 truncate">{user?.full_name}</div>
              <div className="text-[10px] text-cyan-400/90 capitalize">{user?.role}</div>
            </div>
            <button
              onClick={handleLogout}
              title="Sign out"
              className="p-1.5 rounded-md text-slate-400 hover:text-rose-300 hover:bg-navy-800 transition-colors"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-14 sticky top-0 z-20 bg-navy-900/90 backdrop-blur border-b border-navy-600/70 px-4 lg:px-6 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <button
              className="lg:hidden p-1.5 rounded-md text-slate-300 hover:bg-navy-800"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open menu"
            >
              <Menu className="w-5 h-5" />
            </button>
            <span className="text-[11px] font-mono text-amber-300/90 bg-amber-500/10 border border-amber-500/25 px-2.5 py-1 rounded hidden sm:inline-block">
              RESEARCH &amp; DECISION-SUPPORT PROTOTYPE — NOT CERTIFIED FAULT DIAGNOSIS
            </span>
          </div>
          <div className="text-xs text-slate-400 font-mono">{user?.email}</div>
        </header>

        <main className="flex-1 p-4 lg:p-6 max-w-[1600px] w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
};

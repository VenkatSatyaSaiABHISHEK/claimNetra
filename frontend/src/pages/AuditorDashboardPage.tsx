import React, { useState } from 'react';
import {
  LayoutDashboard, FileText, CopyCheck, CheckSquare, ShieldCheck,
  FlaskConical, FileDown, Users, UserPlus, LogOut, Menu, X, ScanSearch, Settings, Activity
} from 'lucide-react';
import { AuthUser } from '../api';
import OverviewPage from './OverviewPage';
import ClaimsAndAuditPage from './ClaimsAndAuditPage';
import ReceiptReviewPage from './ReceiptReviewPage';
import DuplicateIntelligencePage from './DuplicateIntelligencePage';
import ApprovalsPage from './ApprovalsPage';
import PolicyManagementPage from './PolicyManagementPage';
import PolicyPlaygroundPage from './PolicyPlaygroundPage';
import EmployeesAndReportsPage from './EmployeesAndReportsPage';
import NewEmployeePage from './NewEmployeePage';
import ActivityLogPage from './ActivityLogPage';
import SettingsPage from './SettingsPage';
import ThemeToggle from '../components/ThemeToggle';

const AUDITOR_NAV = [
  { id: 'overview', label: 'Audit Overview', icon: LayoutDashboard },
  { id: 'claims', label: 'All Claims & Risk', icon: FileText },
  { id: 'receipt-review', label: 'Receipt Review', icon: ScanSearch },
  { id: 'duplicates', label: 'Flagged & Duplicates', icon: CopyCheck },
  { id: 'approvals', label: 'Approvals', icon: CheckSquare },
  { id: 'policies', label: 'Policies', icon: ShieldCheck },
  { id: 'playground', label: 'Policy Playground', icon: FlaskConical },
  { id: 'employees', label: 'Employee Management', icon: Users },
  { id: 'new-employee', label: 'New Employee', icon: UserPlus },
  { id: 'activity', label: 'Activity Log', icon: Activity },
  { id: 'reports', label: 'Reports & Export', icon: FileDown },
  { id: 'settings', label: 'Settings', icon: Settings },
];

export default function AuditorDashboardPage({
  user,
  onLogout,
}: {
  user: AuthUser;
  onLogout: () => void;
}) {
  const [activeTab, setActiveTab] = useState('overview');
  const [selectedClaimId, setSelectedClaimId] = useState<number | null>(null);
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  const navigate = (tab: string, claimId?: number) => {
    if (claimId) setSelectedClaimId(claimId);
    setActiveTab(tab);
    setMobileOpen(false);
  };

  return (
    <div className="min-h-screen flex bg-slate-50 text-slate-900 overflow-x-hidden">
      {mobileOpen && (
        <div className="fixed inset-0 z-50 md:hidden flex">
          <div
            className="fixed inset-0 bg-slate-900/60 backdrop-blur-xs"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative w-72 max-w-[85vw] bg-slate-900 text-slate-200 flex flex-col h-full shadow-2xl z-10">
            <div className="h-16 flex items-center justify-between px-4 border-b border-slate-800">
              <div className="flex items-center gap-2">
                <ShieldCheck className="w-5 h-5 text-emerald-400" />
                <span className="text-lg font-bold tracking-tight text-white">ClaimNetra</span>
              </div>
              <button
                onClick={() => setMobileOpen(false)}
                aria-label="Close navigation menu"
                className="p-1.5 rounded hover:bg-slate-800 text-slate-400"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            <div className="px-4 py-3 border-b border-slate-800">
              <div className="text-[11px] uppercase tracking-wider text-emerald-300 font-semibold">Auditor Portal</div>
              <div className="text-sm font-medium text-white truncate mt-0.5">{user.name}</div>
              <div className="text-xs text-slate-400 truncate">{user.designation} • {user.id}</div>
            </div>
            <nav className="flex-1 py-4 space-y-1 px-2 overflow-y-auto">
              {AUDITOR_NAV.map(item => {
                const Icon = item.icon;
                const active = activeTab === item.id;
                return (
                  <button
                    key={item.id}
                    onClick={() => navigate(item.id)}
                    className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition ${
                      active ? 'bg-indigo-600 text-white' : 'text-slate-300 hover:bg-slate-800 hover:text-white'
                    }`}
                  >
                    <Icon className="w-4 h-4 shrink-0" />
                    <span>{item.label}</span>
                  </button>
                );
              })}
            </nav>
            <div className="p-3 border-t border-slate-800">
              <button
                onClick={onLogout}
                className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-lg text-sm font-medium text-slate-300 hover:bg-slate-800 hover:text-white transition"
              >
                <LogOut className="w-4 h-4" />
                <span>Sign Out</span>
              </button>
            </div>
          </aside>
        </div>
      )}

      <aside className={`hidden md:flex ${collapsed ? 'w-16' : 'w-64'} bg-slate-900 text-slate-200 flex-col transition-all duration-200 shrink-0`}>
        <div className="h-16 flex items-center justify-between px-4 border-b border-slate-800">
          {!collapsed && (
            <div className="flex items-center gap-2">
              <ShieldCheck className="w-5 h-5 text-emerald-400" />
              <span className="text-lg font-bold tracking-tight text-white">ClaimNetra</span>
            </div>
          )}
          <button onClick={() => setCollapsed(!collapsed)} className="p-1.5 rounded hover:bg-slate-800 text-slate-400">
            <Menu className="w-5 h-5" />
          </button>
        </div>

        {!collapsed && (
          <div className="px-4 py-3 border-b border-slate-800">
            <div className="text-[11px] uppercase tracking-wider text-emerald-300 font-semibold">Auditor Portal</div>
            <div className="text-sm font-medium text-white truncate mt-0.5">{user.name}</div>
            <div className="text-xs text-slate-400 truncate">{user.designation} • {user.id}</div>
          </div>
        )}

        <nav className="flex-1 py-4 space-y-1 px-2 overflow-y-auto">
          {AUDITOR_NAV.map(item => {
            const Icon = item.icon;
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setActiveTab(item.id)}
                className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition ${
                  active ? 'bg-indigo-600 text-white' : 'text-slate-300 hover:bg-slate-800 hover:text-white'
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                {!collapsed && <span>{item.label}</span>}
              </button>
            );
          })}
        </nav>

        <div className="p-3 border-t border-slate-800">
          <button
            onClick={onLogout}
            className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-lg text-sm font-medium text-slate-300 hover:bg-slate-800 hover:text-white transition"
          >
            <LogOut className="w-4 h-4" />
            {!collapsed && <span>Sign Out</span>}
          </button>
        </div>
      </aside>

      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-16 bg-white border-b border-slate-200 px-3 sm:px-4 md:px-8 flex items-center justify-between gap-2 sm:gap-4 shrink-0">
          <div className="flex items-center gap-2.5 min-w-0">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation menu"
              className="md:hidden p-2 -ml-1 rounded-lg text-slate-600 hover:bg-slate-100 shrink-0"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div className="min-w-0">
              <div className="text-sm font-semibold text-slate-900 truncate">ClaimNetra — Auditor Portal</div>
              <div className="text-xs text-slate-500 truncate">{user.name} • {user.designation}</div>
            </div>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            <ThemeToggle />
            <button
              type="button"
              onClick={onLogout}
              className="inline-flex items-center gap-2 px-2.5 sm:px-3.5 py-2 rounded-lg text-sm font-medium text-slate-700 bg-white border border-slate-300 hover:bg-rose-50 hover:text-rose-700 hover:border-rose-200 transition shrink-0"
            >
              <LogOut className="w-4 h-4" />
              <span className="hidden sm:inline">Logout</span>
            </button>
          </div>
        </header>
        <main className="flex-1 p-4 md:p-8 overflow-y-auto">
        {activeTab === 'overview' && <OverviewPage onNavigate={navigate} />}
        {activeTab === 'claims' && <ClaimsAndAuditPage onInspect={id => navigate('receipt-review', id)} />}
        {activeTab === 'receipt-review' && <ReceiptReviewPage claimId={selectedClaimId} />}
        {activeTab === 'duplicates' && <DuplicateIntelligencePage />}
        {activeTab === 'approvals' && <ApprovalsPage role={user.designation} />}
        {activeTab === 'policies' && <PolicyManagementPage />}
        {activeTab === 'playground' && <PolicyPlaygroundPage />}
        {activeTab === 'employees' && <EmployeesAndReportsPage mode="employees" />}
        {activeTab === 'new-employee' && <NewEmployeePage onCreated={() => setActiveTab('employees')} />}
        {activeTab === 'activity' && (
          <ActivityLogPage user={user} onInspectClaim={id => navigate('receipt-review', id)} />
        )}
        {activeTab === 'reports' && <EmployeesAndReportsPage mode="reports" />}
        {activeTab === 'settings' && (
          <SettingsPage user={user} onLogout={onLogout} onNavigateTab={tab => setActiveTab(tab)} />
        )}
        </main>
      </div>
    </div>
  );
}

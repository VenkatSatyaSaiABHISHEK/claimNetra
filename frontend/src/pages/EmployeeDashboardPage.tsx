import React, { useEffect, useState } from 'react';
import {
  LayoutDashboard, PlusCircle, FileText, ScanSearch, LogOut, Menu, X, Activity,
  Clock, CheckCircle2, XCircle, AlertTriangle, IndianRupee, ShieldCheck, Settings
} from 'lucide-react';
import { api, AuthUser, STATUS_COLORS } from '../api';
import NewClaimPage from './NewClaimPage';
import ReceiptReviewPage from './ReceiptReviewPage';
import ActivityLogPage from './ActivityLogPage';
import SettingsPage from './SettingsPage';
import ThemeToggle from '../components/ThemeToggle';

const EMPLOYEE_NAV = [
  { id: 'overview', label: 'My Overview', icon: LayoutDashboard },
  { id: 'new-claim', label: 'Submit Claim', icon: PlusCircle },
  { id: 'my-claims', label: 'My Claims', icon: FileText },
  { id: 'feedback', label: 'Receipt & AI Feedback', icon: ScanSearch },
  { id: 'activity', label: 'Activity Log', icon: Activity },
  { id: 'settings', label: 'Settings', icon: Settings },
];

export default function EmployeeDashboardPage({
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
  const [summary, setSummary] = useState<any>(null);
  const [claims, setClaims] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadData = async () => {
    setLoading(true);
    setError('');
    try {
      const [sumRes, clmRes] = await Promise.all([
        api.get('/employee/summary'),
        api.get('/claims'),
      ]);
      setSummary(sumRes.data);
      setClaims(clmRes.data);
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to load your claims.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const inspectClaim = (claimId: number) => {
    setSelectedClaimId(claimId);
    setActiveTab('feedback');
  };

  const kpis = summary ? [
    { label: 'Total Claims', value: summary.total_claims, icon: FileText, color: 'text-indigo-600 bg-indigo-50' },
    { label: 'Pending', value: summary.pending_claims, icon: Clock, color: 'text-amber-600 bg-amber-50' },
    { label: 'Approved', value: summary.approved_claims, icon: CheckCircle2, color: 'text-emerald-600 bg-emerald-50' },
    { label: 'Flagged / Info', value: summary.flagged_claims, icon: AlertTriangle, color: 'text-sky-600 bg-sky-50' },
    { label: 'Rejected', value: summary.rejected_claims, icon: XCircle, color: 'text-rose-600 bg-rose-50' },
    { label: 'Total Claimed', value: `₹${Number(summary.total_claimed).toLocaleString('en-IN')}`, icon: IndianRupee, color: 'text-slate-700 bg-slate-100' },
  ] : [];

  const handleSelectTab = (tabId: string) => {
    setActiveTab(tabId);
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
                <ShieldCheck className="w-5 h-5 text-indigo-400" />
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
              <div className="text-[11px] uppercase tracking-wider text-indigo-300 font-semibold">Employee Portal</div>
              <div className="text-sm font-medium text-white truncate mt-0.5">{user.name}</div>
              <div className="text-xs text-slate-400 truncate">{user.department} • {user.id}</div>
            </div>
            <nav className="flex-1 py-4 space-y-1 px-2 overflow-y-auto">
              {EMPLOYEE_NAV.map(item => {
                const Icon = item.icon;
                const active = activeTab === item.id;
                return (
                  <button
                    key={item.id}
                    onClick={() => handleSelectTab(item.id)}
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
              <ShieldCheck className="w-5 h-5 text-indigo-400" />
              <span className="text-lg font-bold tracking-tight text-white">ClaimNetra</span>
            </div>
          )}
          <button onClick={() => setCollapsed(!collapsed)} className="p-1.5 rounded hover:bg-slate-800 text-slate-400">
            <Menu className="w-5 h-5" />
          </button>
        </div>

        {!collapsed && (
          <div className="px-4 py-3 border-b border-slate-800">
            <div className="text-[11px] uppercase tracking-wider text-indigo-300 font-semibold">Employee Portal</div>
            <div className="text-sm font-medium text-white truncate mt-0.5">{user.name}</div>
            <div className="text-xs text-slate-400 truncate">{user.department} • {user.id}</div>
          </div>
        )}

        <nav className="flex-1 py-4 space-y-1 px-2 overflow-y-auto">
          {EMPLOYEE_NAV.map(item => {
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
              <div className="text-sm font-semibold text-slate-900 truncate">ClaimNetra — Employee Portal</div>
              <div className="text-xs text-slate-500 truncate">{user.name} • {user.department}</div>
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
        {activeTab === 'overview' && (
          <div className="space-y-6">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h1 className="text-2xl font-bold text-slate-900">Welcome, {user.name}</h1>
                <p className="text-sm text-slate-500">Submit receipts, track claim status, and review AI policy feedback.</p>
              </div>
              <button
                onClick={() => setActiveTab('new-claim')}
                className="px-4 py-2 bg-indigo-600 text-white text-sm font-medium rounded-lg hover:bg-indigo-700 transition flex items-center gap-2"
              >
                <PlusCircle className="w-4 h-4" /> Submit New Claim
              </button>
            </div>

            {error && <div className="p-3 bg-rose-50 border border-rose-200 text-rose-700 rounded-lg text-sm">{error}</div>}

            {loading ? (
              <div className="p-8 text-center text-slate-500">Loading your dashboard...</div>
            ) : (
              <>
                <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4">
                  {kpis.map((k, i) => {
                    const Icon = k.icon;
                    return (
                      <div key={i} className="bg-white p-4 rounded-xl border border-slate-200 shadow-sm">
                        <div className={`w-9 h-9 rounded-lg flex items-center justify-center mb-3 ${k.color}`}>
                          <Icon className="w-5 h-5" />
                        </div>
                        <div className="text-xs font-medium text-slate-500">{k.label}</div>
                        <div className="text-xl font-bold text-slate-900 mt-1">{k.value}</div>
                      </div>
                    );
                  })}
                </div>

                <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
                  <div className="px-5 py-4 border-b border-slate-200 flex items-center justify-between">
                    <h2 className="text-base font-semibold text-slate-800">Recent Personal Claims</h2>
                    <button onClick={() => setActiveTab('my-claims')} className="text-sm text-indigo-600 hover:underline">View all</button>
                  </div>
                  <div className="overflow-x-auto">
                    <table className="w-full text-sm text-left">
                      <thead className="bg-slate-50 text-slate-500 border-b">
                        <tr>
                          <th className="px-5 py-3">Claim #</th>
                          <th className="px-5 py-3">Purpose</th>
                          <th className="px-5 py-3">Date</th>
                          <th className="px-5 py-3">Claimed</th>
                          <th className="px-5 py-3">Allowed</th>
                          <th className="px-5 py-3">Status</th>
                          <th className="px-5 py-3">Feedback</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {summary?.recent_claims?.map((c: any) => (
                          <tr key={c.id} className="hover:bg-slate-50">
                            <td className="px-5 py-3 font-medium">{c.claim_number}</td>
                            <td className="px-5 py-3 text-slate-600 max-w-xs truncate">{c.business_purpose || '-'}</td>
                            <td className="px-5 py-3 text-slate-500">{c.submission_date}</td>
                            <td className="px-5 py-3 font-medium">₹{Number(c.total_claimed).toLocaleString('en-IN')}</td>
                            <td className="px-5 py-3 text-emerald-700 font-medium">₹{Number(c.total_allowed).toLocaleString('en-IN')}</td>
                            <td className="px-5 py-3">
                              <span className={`px-2.5 py-0.5 rounded-full text-xs font-medium border ${STATUS_COLORS[c.status] || 'bg-slate-100'}`}>
                                {c.status}
                              </span>
                            </td>
                            <td className="px-5 py-3">
                              <button onClick={() => inspectClaim(c.id)} className="text-indigo-600 hover:underline font-medium">
                                View AI Feedback
                              </button>
                            </td>
                          </tr>
                        ))}
                        {(!summary?.recent_claims || summary.recent_claims.length === 0) && (
                          <tr>
                            <td colSpan={7} className="px-5 py-8 text-center text-slate-400">
                              You haven't submitted any expense claims yet. Click "Submit New Claim" to get started.
                            </td>
                          </tr>
                        )}
                      </tbody>
                    </table>
                  </div>
                </div>
              </>
            )}
          </div>
        )}

        {activeTab === 'new-claim' && (
          <NewClaimPage
            currentUser={user}
            onClaimCreated={(id) => {
              loadData();
              inspectClaim(id);
            }}
          />
        )}

        {activeTab === 'my-claims' && (
          <div className="space-y-6">
            <div className="flex items-center justify-between">
              <div>
                <h1 className="text-2xl font-bold text-slate-900">My Expense Claims</h1>
                <p className="text-sm text-slate-500">Complete history of your submitted claims</p>
              </div>
              <button onClick={loadData} className="px-3 py-1.5 border border-slate-300 bg-white rounded-lg text-sm hover:bg-slate-50">
                Refresh
              </button>
            </div>
            <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full text-sm text-left">
                  <thead className="bg-slate-50 text-slate-500 border-b">
                    <tr>
                      <th className="px-4 py-3">Claim #</th>
                      <th className="px-4 py-3">Reference</th>
                      <th className="px-4 py-3">Purpose</th>
                      <th className="px-4 py-3">Date</th>
                      <th className="px-4 py-3">Claimed</th>
                      <th className="px-4 py-3">Allowed</th>
                      <th className="px-4 py-3">Status</th>
                      <th className="px-4 py-3">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {claims.map(c => (
                      <tr key={c.id} className="hover:bg-slate-50">
                        <td className="px-4 py-3 font-medium">{c.claim_number}</td>
                        <td className="px-4 py-3 text-slate-500">{c.reference_id || '-'}</td>
                        <td className="px-4 py-3 text-slate-600 max-w-xs truncate">{c.business_purpose || '-'}</td>
                        <td className="px-4 py-3 text-slate-500">{c.submission_date}</td>
                        <td className="px-4 py-3 font-medium">₹{c.total_claimed}</td>
                        <td className="px-4 py-3 text-emerald-700 font-medium">₹{c.total_allowed}</td>
                        <td className="px-4 py-3">
                          <span className={`px-2 py-0.5 rounded-full text-xs font-medium border ${STATUS_COLORS[c.status] || 'bg-slate-100'}`}>
                            {c.status}
                          </span>
                        </td>
                        <td className="px-4 py-3">
                          <button onClick={() => inspectClaim(c.id)} className="text-indigo-600 hover:underline font-medium">
                            Inspect
                          </button>
                        </td>
                      </tr>
                    ))}
                    {claims.length === 0 && (
                      <tr>
                        <td colSpan={8} className="px-4 py-8 text-center text-slate-400">No claims found.</td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}

        {activeTab === 'feedback' && (
          <ReceiptReviewPage claimId={selectedClaimId} />
        )}
        {activeTab === 'activity' && (
          <ActivityLogPage user={user} onInspectClaim={inspectClaim} />
        )}
        {activeTab === 'settings' && (
          <SettingsPage user={user} onLogout={onLogout} />
        )}
        </main>
      </div>
    </div>
  );
}

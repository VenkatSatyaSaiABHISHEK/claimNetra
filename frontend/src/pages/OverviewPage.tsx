import React, { useEffect, useState } from 'react';
import { api, STATUS_COLORS } from '../api';
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, PieChart, Pie, Cell
} from 'recharts';
import { FileCheck, Clock, AlertTriangle, XCircle, IndianRupee, TrendingUp } from 'lucide-react';

const PIE_COLORS = ['#4f46e5', '#10b981', '#f59e0b', '#ef4444', '#0ea5e9'];

export default function OverviewPage({ onNavigate }: { onNavigate: (tab: string, claimId?: number) => void }) {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.get('/dashboard').then(res => setData(res.data)).finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="p-8 text-slate-500">Loading dashboard metrics...</div>;
  if (!data) return <div className="p-8 text-rose-600">Failed to load dashboard.</div>;

  const kpis = [
    { label: 'Total Claims', value: data.total_claims, icon: FileCheck, color: 'text-indigo-600 bg-indigo-50' },
    { label: 'Pending Review', value: data.pending_claims, icon: Clock, color: 'text-amber-600 bg-amber-50' },
    { label: 'Approved', value: data.approved_claims, icon: TrendingUp, color: 'text-emerald-600 bg-emerald-50' },
    { label: 'Flagged / Needs Info', value: data.flagged_claims, icon: AlertTriangle, color: 'text-sky-600 bg-sky-50' },
    { label: 'Rejected', value: data.rejected_claims, icon: XCircle, color: 'text-rose-600 bg-rose-50' },
    { label: 'Total Claimed', value: `₹${Number(data.total_claimed).toLocaleString('en-IN')}`, icon: IndianRupee, color: 'text-slate-700 bg-slate-100' },
  ];

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Executive Overview</h1>
          <p className="text-sm text-slate-500">Meridian Services Pvt Ltd • Real-time Expense Audit Intelligence</p>
        </div>
        <button
          onClick={() => onNavigate('claims')}
          className="px-4 py-2 bg-indigo-600 text-white text-sm font-medium rounded-lg hover:bg-indigo-700 transition"
        >
          Review All Claims
        </button>
      </div>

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

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
          <h2 className="text-base font-semibold text-slate-800 mb-4">Monthly Claimed vs Allowed (INR)</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.monthly_trends}>
                <XAxis dataKey="month" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="claimed" name="Claimed" fill="#4f46e5" radius={[4, 4, 0, 0]} />
                <Bar dataKey="allowed" name="Allowed" fill="#10b981" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
          <h2 className="text-base font-semibold text-slate-800 mb-4">Department Expense Distribution</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={data.department_distribution} dataKey="amount" nameKey="department" cx="50%" cy="50%" outerRadius={85} label>
                  {data.department_distribution.map((_: any, idx: number) => (
                    <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {data.policy_violations?.length > 0 && (
        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
          <h2 className="text-base font-semibold text-slate-800 mb-3">Policy Violation Summary</h2>
          <div className="flex flex-wrap gap-3">
            {data.policy_violations.map((v: any) => (
              <div key={v.status} className="inline-flex items-center gap-2 px-3 py-1.5 rounded-lg bg-slate-50 border border-slate-200 text-sm">
                <span className={`px-2 py-0.5 rounded-full text-xs font-semibold border ${STATUS_COLORS[v.status] || 'bg-slate-100'}`}>
                  {v.status}
                </span>
                <span className="font-bold text-slate-900">{v.count}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-200 flex items-center justify-between">
          <h2 className="text-base font-semibold text-slate-800">Recent Claim Activity</h2>
          <button onClick={() => onNavigate('claims')} className="text-sm text-indigo-600 hover:underline">View all</button>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 text-slate-500 font-medium border-b border-slate-200">
              <tr>
                <th className="px-5 py-3">Claim #</th>
                <th className="px-5 py-3">Employee</th>
                <th className="px-5 py-3">Date</th>
                <th className="px-5 py-3">Amount</th>
                <th className="px-5 py-3">Status</th>
                <th className="px-5 py-3">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.recent_activity.map((c: any) => (
                <tr key={c.id} className="hover:bg-slate-50">
                  <td className="px-5 py-3 font-medium text-slate-900">{c.claim_number}</td>
                  <td className="px-5 py-3 text-slate-700">{c.employee_name}</td>
                  <td className="px-5 py-3 text-slate-500">{c.submission_date}</td>
                  <td className="px-5 py-3 font-medium">₹{Number(c.total_claimed).toLocaleString('en-IN')}</td>
                  <td className="px-5 py-3">
                    <span className={`px-2.5 py-0.5 rounded-full text-xs font-medium border ${STATUS_COLORS[c.status] || 'bg-slate-100 text-slate-700'}`}>
                      {c.status}
                    </span>
                  </td>
                  <td className="px-5 py-3">
                    <button onClick={() => onNavigate('receipt-review', c.id)} className="text-indigo-600 hover:underline font-medium">
                      Inspect
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

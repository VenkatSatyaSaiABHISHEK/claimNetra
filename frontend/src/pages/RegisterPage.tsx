import React, { useState } from 'react';
import { ShieldCheck, CheckCircle2, AlertCircle, ArrowLeft, UserPlus } from 'lucide-react';
import { api } from '../api';
import ThemeToggle from '../components/ThemeToggle';

export default function RegisterPage({ onGoToLogin }: { onGoToLogin: () => void }) {
  const [form, setForm] = useState({
    full_name: '',
    employee_id: '',
    email: '',
    phone: '',
    department: 'Sales',
    designation: 'Consultant',
    city: 'Hyderabad',
    password: '',
    confirm_password: '',
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [submitted, setSubmitted] = useState<any>(null);

  const handleChange = (field: string, value: string) => {
    setForm(prev => ({ ...prev, [field]: value }));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    if (form.password.length < 6) {
      setError('Password must be at least 6 characters long.');
      return;
    }
    if (form.password !== form.confirm_password) {
      setError('Password and Confirm Password do not match.');
      return;
    }
    setLoading(true);
    try {
      const res = await api.post('/auth/register', form);
      setSubmitted(res.data);
    } catch (err: any) {
      if (err?.response?.data?.detail) {
        setError(err.response.data.detail);
      } else if (!err?.response) {
        setError('Cannot reach the backend server. Please verify FastAPI is running on http://127.0.0.1:8000.');
      } else {
        setError('Registration failed. Please check your details and try again.');
      }
    } finally {
      setLoading(false);
    }
  };

  if (submitted) {
    return (
      <div className="min-h-screen bg-slate-100 dark:bg-slate-950 flex flex-col items-center justify-center p-4 relative">
        <div className="absolute top-4 right-4 z-10">
          <ThemeToggle />
        </div>
        <div className="w-full max-w-md bg-white rounded-2xl shadow-2xl p-8 text-center space-y-4 border border-slate-200 dark:border-slate-700">
          <div className="w-14 h-14 rounded-full bg-emerald-100 text-emerald-600 flex items-center justify-center mx-auto">
            <CheckCircle2 className="w-8 h-8" />
          </div>
          <h1 className="text-2xl font-bold text-slate-900">Registration Submitted</h1>
          <p className="text-sm text-slate-600">
            Thank you, <span className="font-semibold text-slate-900">{submitted.employee.name}</span> ({submitted.employee.id}).
          </p>
          <div className="p-4 rounded-xl bg-amber-50 border border-amber-200 text-amber-800 text-sm">
            Your account status is <strong>PENDING</strong> and is waiting for admin approval before you can sign in.
          </div>
          <button
            type="button"
            onClick={onGoToLogin}
            className="w-full py-2.5 bg-indigo-600 text-white text-sm font-semibold rounded-lg hover:bg-indigo-700 transition inline-flex items-center justify-center gap-2"
          >
            <ArrowLeft className="w-4 h-4" /> Back to Sign In
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-100 dark:bg-slate-950 flex flex-col items-center justify-center p-4 py-10 relative">
      <div className="absolute top-4 right-4 z-10">
        <ThemeToggle />
      </div>
      <div className="w-full max-w-xl bg-white rounded-2xl shadow-2xl overflow-hidden border border-slate-200 dark:border-slate-700">
        <div className="bg-gradient-to-r from-indigo-600 to-slate-900 px-8 py-6 text-white flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-white/15 flex items-center justify-center">
              <ShieldCheck className="w-6 h-6 text-white" />
            </div>
            <div>
              <h1 className="text-xl font-bold tracking-tight">New Employee Registration</h1>
              <p className="text-xs text-indigo-100">Meridian Services Pvt Ltd • ClaimNetra Onboarding</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onGoToLogin}
            className="text-xs text-indigo-100 hover:text-white inline-flex items-center gap-1 shrink-0"
          >
            <ArrowLeft className="w-3.5 h-3.5" /> Sign In
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-6 md:p-8 space-y-4">
          {error && (
            <div className="p-3 bg-rose-50 border border-rose-200 text-rose-700 rounded-lg text-sm flex items-center gap-2">
              <AlertCircle className="w-4 h-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Full Name *</label>
              <input
                type="text"
                required
                value={form.full_name}
                onChange={e => handleChange('full_name', e.target.value)}
                placeholder="e.g., Priya Verma"
                className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-indigo-500 outline-none"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Employee ID *</label>
              <input
                type="text"
                required
                value={form.employee_id}
                onChange={e => handleChange('employee_id', e.target.value)}
                placeholder="e.g., E031"
                className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-indigo-500 outline-none uppercase"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Company Email *</label>
              <input
                type="email"
                required
                value={form.email}
                onChange={e => handleChange('email', e.target.value)}
                placeholder="priya@example.com"
                className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-indigo-500 outline-none"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Phone Number *</label>
              <input
                type="tel"
                required
                value={form.phone}
                onChange={e => handleChange('phone', e.target.value)}
                placeholder="+91 9876543210"
                className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-indigo-500 outline-none"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Department *</label>
              <select
                value={form.department}
                onChange={e => handleChange('department', e.target.value)}
                className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-indigo-500 outline-none bg-white"
              >
                {['Sales', 'Delivery', 'Support', 'Consulting', 'Finance', 'HR', 'Engineering'].map(d => (
                  <option key={d} value={d}>{d}</option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Designation *</label>
              <input
                type="text"
                required
                value={form.designation}
                onChange={e => handleChange('designation', e.target.value)}
                placeholder="e.g., Consultant"
                className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-indigo-500 outline-none"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Base City</label>
              <input
                type="text"
                value={form.city}
                onChange={e => handleChange('city', e.target.value)}
                placeholder="Hyderabad"
                className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-indigo-500 outline-none"
              />
            </div>

            <div className="hidden md:block" />

            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Password *</label>
              <input
                type="password"
                required
                minLength={6}
                value={form.password}
                onChange={e => handleChange('password', e.target.value)}
                placeholder="Min 6 characters"
                className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-indigo-500 outline-none"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Confirm Password *</label>
              <input
                type="password"
                required
                minLength={6}
                value={form.confirm_password}
                onChange={e => handleChange('confirm_password', e.target.value)}
                placeholder="Re-enter password"
                className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-indigo-500 outline-none"
              />
            </div>
          </div>

          <p className="text-xs text-slate-500 bg-slate-50 border border-slate-200 rounded-lg p-3">
            New accounts are automatically assigned the <strong>EMPLOYEE</strong> role with <strong>PENDING</strong> status until approved by an administrator.
          </p>

          <button
            type="submit"
            disabled={loading}
            className="w-full py-2.5 bg-indigo-600 text-white text-sm font-semibold rounded-lg hover:bg-indigo-700 disabled:opacity-50 transition inline-flex items-center justify-center gap-2"
          >
            <UserPlus className="w-4 h-4" />
            {loading ? 'Submitting Registration...' : 'Register Account'}
          </button>
        </form>
      </div>
    </div>
  );
}

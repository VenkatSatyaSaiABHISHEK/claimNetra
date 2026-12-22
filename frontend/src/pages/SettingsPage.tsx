import React, { useEffect, useState } from 'react';
import {
  User, Lock, Palette, Bell, Shield, Building2,
  Eye, EyeOff, CheckCircle2, AlertCircle, LogOut, Sun, Moon, Monitor, Upload
} from 'lucide-react';
import { api, AuthUser, getStoredToken, setStoredAuth, STATUS_COLORS } from '../api';
import { useTheme, ThemePreference } from '../ThemeContext';

type SettingsTab = 'profile' | 'security' | 'appearance' | 'notifications' | 'privacy' | 'company';

function passwordStrength(pw: string): { label: string; score: number; color: string } {
  if (!pw) return { label: '', score: 0, color: 'bg-slate-200' };
  let score = 0;
  if (pw.length >= 6) score++;
  if (pw.length >= 10) score++;
  if (/[A-Z]/.test(pw) && /[a-z]/.test(pw)) score++;
  if (/\d/.test(pw)) score++;
  if (/[^A-Za-z0-9]/.test(pw)) score++;
  if (score <= 1) return { label: 'Weak', score: 25, color: 'bg-rose-500' };
  if (score <= 3) return { label: 'Moderate', score: 60, color: 'bg-amber-500' };
  return { label: 'Strong', score: 100, color: 'bg-emerald-500' };
}

export default function SettingsPage({
  user,
  onLogout,
  onUserUpdated,
  onNavigateTab,
}: {
  user: AuthUser;
  onLogout: () => void;
  onUserUpdated?: (u: AuthUser) => void;
  onNavigateTab?: (tab: string) => void;
}) {
  const isAdmin = user.role === 'auditor';
  const { preference, setTheme } = useTheme();
  const [tab, setTab] = useState<SettingsTab>('profile');
  const [msg, setMsg] = useState('');
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);
  const [dirty, setDirty] = useState(false);

  // Profile state
  const [profileInitial, setProfileInitial] = useState<AuthUser>(user);
  const [profile, setProfile] = useState<AuthUser>(user);

  // Security state
  const [pwForm, setPwForm] = useState({ current_password: '', new_password: '', confirm_new_password: '' });
  const [showPw, setShowPw] = useState({ current: false, next: false, confirm: false });

  // Notification state
  const [notifInitial, setNotifInitial] = useState({
    notify_email: true,
    notify_claim_submission: true,
    notify_claim_approval: true,
    notify_claim_rejection: true,
    notify_account_activity: true,
    notify_admin_announcements: true,
  });
  const [notifs, setNotifs] = useState(notifInitial);

  // Company settings state (admin only)
  const [companyInitial, setCompanyInitial] = useState({
    company_name: '',
    company_gstin: '',
    company_contact_email: '',
    company_head_office: '',
    company_logo: '' as string | null,
    default_registration_approval: 'PENDING',
    currency: 'INR',
  });
  const [company, setCompany] = useState(companyInitial);

  useEffect(() => {
    api.get('/auth/me').then(res => {
      setProfileInitial(res.data);
      setProfile(res.data);
    }).catch(() => {});

    api.get('/settings/notifications').then(res => {
      setNotifInitial(res.data);
      setNotifs(res.data);
    }).catch(() => {});

    if (isAdmin) {
      api.get('/settings/company').then(res => {
        setCompanyInitial(res.data);
        setCompany(res.data);
      }).catch(() => {});
    }
  }, [isAdmin]);

  const switchTab = (next: SettingsTab) => {
    if (dirty && !window.confirm('You have unsaved changes. Discard them and switch tabs?')) {
      return;
    }
    setDirty(false);
    setMsg('');
    setError('');
    setTab(next);
  };

  const handleImageUpload = (file: File | undefined, onDone: (dataUrl: string) => void) => {
    if (!file) return;
    if (file.size > 1024 * 1024) {
      setError('Image must be smaller than 1 MB.');
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === 'string') {
        onDone(reader.result);
        setDirty(true);
      }
    };
    reader.readAsDataURL(file);
  };

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setMsg('');
    setError('');
    try {
      const res = await api.put('/auth/me', {
        name: profile.name,
        email: profile.email,
        phone: profile.phone,
        department: profile.department,
        designation: profile.designation,
        city: profile.city,
        profile_picture: profile.profile_picture ?? '',
      });
      const updated = res.data as AuthUser;
      const tok = getStoredToken();
      if (tok) setStoredAuth(tok, updated);
      setProfileInitial(updated);
      setProfile(updated);
      setDirty(false);
      setMsg('Profile updated successfully.');
      onUserUpdated?.(updated);
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to update profile.');
    } finally {
      setSaving(false);
    }
  };

  const handleChangePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg('');
    setError('');
    if (pwForm.new_password.length < 6) {
      setError('New password must be at least 6 characters long.');
      return;
    }
    if (pwForm.new_password !== pwForm.confirm_new_password) {
      setError('New password and confirmation do not match.');
      return;
    }
    setSaving(true);
    try {
      const res = await api.post('/auth/change-password', pwForm);
      if (res.data.access_token) {
        setStoredAuth(res.data.access_token, profileInitial);
      }
      setPwForm({ current_password: '', new_password: '', confirm_new_password: '' });
      setDirty(false);
      setMsg('Password changed successfully. Previous sessions were revoked.');
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to change password.');
    } finally {
      setSaving(false);
    }
  };

  const handleLogoutAll = async () => {
    if (!window.confirm('Sign out from all active devices and sessions?')) return;
    setSaving(true);
    setError('');
    try {
      await api.post('/auth/logout-all');
      onLogout();
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to revoke sessions.');
      setSaving(false);
    }
  };

  const handleSaveNotifs = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setMsg('');
    setError('');
    try {
      const res = await api.put('/settings/notifications', notifs);
      setNotifInitial(notifs);
      setDirty(false);
      setMsg(res.data.message || 'Notification preferences saved.');
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to save notification preferences.');
    } finally {
      setSaving(false);
    }
  };

  const handleSaveCompany = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setMsg('');
    setError('');
    try {
      const res = await api.put('/settings/company', company);
      setCompanyInitial(res.data);
      setCompany(res.data);
      setDirty(false);
      setMsg(res.data.message || 'Company settings saved.');
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to save company settings.');
    } finally {
      setSaving(false);
    }
  };

  const tabs: { id: SettingsTab; label: string; icon: any }[] = [
    { id: 'profile', label: 'My Profile', icon: User },
    { id: 'security', label: 'Account Security', icon: Lock },
    { id: 'appearance', label: 'Appearance', icon: Palette },
    { id: 'notifications', label: 'Notifications', icon: Bell },
    { id: 'privacy', label: 'Privacy', icon: Shield },
    ...(isAdmin ? [{ id: 'company' as SettingsTab, label: 'Company Settings', icon: Building2 }] : []),
  ];

  const strength = passwordStrength(pwForm.new_password);

  return (
    <div className="max-w-5xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Settings</h1>
        <p className="text-sm text-slate-500">Manage your profile, security, appearance, notifications, and account preferences.</p>
      </div>

      {msg && (
        <div className="p-3 bg-emerald-50 border border-emerald-200 text-emerald-800 rounded-lg text-sm flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 shrink-0" /> <span>{msg}</span>
        </div>
      )}
      {error && (
        <div className="p-3 bg-rose-50 border border-rose-200 text-rose-700 rounded-lg text-sm flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" /> <span>{error}</span>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
        {/* Tabs Nav */}
        <nav className="bg-white rounded-xl border border-slate-200 p-2 space-y-1 h-fit shadow-sm">
          {tabs.map(t => {
            const Icon = t.icon;
            const active = tab === t.id;
            return (
              <button
                key={t.id}
                type="button"
                onClick={() => switchTab(t.id)}
                className={`w-full flex items-center gap-2.5 px-3 py-2.5 rounded-lg text-sm font-medium transition ${
                  active
                    ? 'bg-indigo-600 text-white'
                    : 'text-slate-700 hover:bg-slate-100'
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{t.label}</span>
              </button>
            );
          })}
        </nav>

        {/* Tab Content */}
        <div className="md:col-span-3">
          {tab === 'profile' && (
            <form onSubmit={handleSaveProfile} className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-5">
              <div className="flex items-center gap-4">
                {profile.profile_picture ? (
                  <img src={profile.profile_picture} alt="Profile" className="w-16 h-16 rounded-full object-cover border border-slate-200" />
                ) : (
                  <div className="w-16 h-16 rounded-full bg-indigo-100 text-indigo-700 flex items-center justify-center text-xl font-bold">
                    {(profile.name || 'U').charAt(0).toUpperCase()}
                  </div>
                )}
                <div>
                  <label className="inline-flex items-center gap-2 px-3 py-1.5 rounded-lg border border-slate-300 text-xs font-medium cursor-pointer hover:bg-slate-50">
                    <Upload className="w-3.5 h-3.5" /> Change Photo
                    <input type="file" accept="image/*" className="hidden" onChange={e => handleImageUpload(e.target.files?.[0], url => setProfile(p => ({ ...p, profile_picture: url })))} />
                  </label>
                  <p className="text-[11px] text-slate-400 mt-1">JPG/PNG up to 1 MB</p>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
                <div>
                  <label className="block text-xs font-medium text-slate-500 mb-1">Full Name</label>
                  <input required className="w-full px-3 py-2 border border-slate-300 rounded-lg" value={profile.name || ''} onChange={e => { setProfile({ ...profile, name: e.target.value }); setDirty(true); }} />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-500 mb-1">Employee ID (Read-only)</label>
                  <input disabled className="w-full px-3 py-2 border border-slate-200 bg-slate-50 text-slate-500 rounded-lg font-mono" value={profile.id || ''} />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-500 mb-1">Company Email</label>
                  <input required type="email" className="w-full px-3 py-2 border border-slate-300 rounded-lg" value={profile.email || ''} onChange={e => { setProfile({ ...profile, email: e.target.value }); setDirty(true); }} />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-500 mb-1">Phone Number</label>
                  <input className="w-full px-3 py-2 border border-slate-300 rounded-lg" value={profile.phone || ''} onChange={e => { setProfile({ ...profile, phone: e.target.value }); setDirty(true); }} placeholder="+91 9876543210" />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-500 mb-1">Department</label>
                  <input className="w-full px-3 py-2 border border-slate-300 rounded-lg" value={profile.department || ''} onChange={e => { setProfile({ ...profile, department: e.target.value }); setDirty(true); }} />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-500 mb-1">Designation</label>
                  <input className="w-full px-3 py-2 border border-slate-300 rounded-lg" value={profile.designation || ''} onChange={e => { setProfile({ ...profile, designation: e.target.value }); setDirty(true); }} />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-500 mb-1">Base City</label>
                  <input className="w-full px-3 py-2 border border-slate-300 rounded-lg" value={profile.city || ''} onChange={e => { setProfile({ ...profile, city: e.target.value }); setDirty(true); }} />
                </div>
              </div>

              <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
                <button type="button" onClick={() => { setProfile(profileInitial); setDirty(false); setMsg(''); setError(''); }} className="px-4 py-2 border border-slate-300 rounded-lg text-sm hover:bg-slate-50">
                  Cancel
                </button>
                <button type="submit" disabled={saving} className="px-4 py-2 bg-indigo-600 text-white rounded-lg text-sm font-medium hover:bg-indigo-700 disabled:opacity-50">
                  {saving ? 'Saving...' : 'Save Changes'}
                </button>
              </div>
            </form>
          )}

          {tab === 'security' && (
            <div className="space-y-5">
              <form onSubmit={handleChangePassword} className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-4">
                <h2 className="text-base font-semibold text-slate-900">Change Password</h2>
                {([
                  { key: 'current_password', showKey: 'current', label: 'Current Password' },
                  { key: 'new_password', showKey: 'next', label: 'New Password' },
                  { key: 'confirm_new_password', showKey: 'confirm', label: 'Confirm New Password' },
                ] as const).map(field => (
                  <div key={field.key}>
                    <label className="block text-xs font-medium text-slate-500 mb-1">{field.label}</label>
                    <div className="relative">
                      <input
                        type={showPw[field.showKey] ? 'text' : 'password'}
                        required
                        className="w-full pl-3 pr-10 py-2 border border-slate-300 rounded-lg text-sm"
                        value={pwForm[field.key]}
                        onChange={e => { setPwForm({ ...pwForm, [field.key]: e.target.value }); setDirty(true); }}
                      />
                      <button
                        type="button"
                        onClick={() => setShowPw({ ...showPw, [field.showKey]: !showPw[field.showKey] })}
                        className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
                        aria-label="Toggle password visibility"
                      >
                        {showPw[field.showKey] ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                      </button>
                    </div>
                  </div>
                ))}

                {pwForm.new_password && (
                  <div className="space-y-1">
                    <div className="h-1.5 w-full bg-slate-200 rounded-full overflow-hidden">
                      <div className={`h-full transition-all ${strength.color}`} style={{ width: `${strength.score}%` }} />
                    </div>
                    <div className="text-xs text-slate-500">Strength: <span className="font-semibold">{strength.label}</span></div>
                  </div>
                )}

                <div className="flex justify-end gap-2 pt-2">
                  <button type="button" onClick={() => { setPwForm({ current_password: '', new_password: '', confirm_new_password: '' }); setDirty(false); }} className="px-4 py-2 border border-slate-300 rounded-lg text-sm">
                    Cancel
                  </button>
                  <button type="submit" disabled={saving} className="px-4 py-2 bg-indigo-600 text-white rounded-lg text-sm font-medium hover:bg-indigo-700 disabled:opacity-50">
                    {saving ? 'Updating...' : 'Update Password'}
                  </button>
                </div>
              </form>

              <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-3">
                <h2 className="text-base font-semibold text-slate-900">Active Sessions</h2>
                <p className="text-sm text-slate-500">Sign out of your current browser or revoke all issued tokens across every device.</p>
                <div className="flex flex-wrap gap-3">
                  <button type="button" onClick={onLogout} className="inline-flex items-center gap-2 px-4 py-2 border border-slate-300 rounded-lg text-sm font-medium hover:bg-slate-50">
                    <LogOut className="w-4 h-4" /> Logout Current Session
                  </button>
                  <button type="button" onClick={handleLogoutAll} disabled={saving} className="inline-flex items-center gap-2 px-4 py-2 bg-rose-600 text-white rounded-lg text-sm font-medium hover:bg-rose-700 disabled:opacity-50">
                    <LogOut className="w-4 h-4" /> Logout From All Sessions
                  </button>
                </div>
              </div>
            </div>
          )}

          {tab === 'appearance' && (
            <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-4">
              <div>
                <h2 className="text-base font-semibold text-slate-900">Appearance</h2>
                <p className="text-sm text-slate-500">Choose how ClaimNetra looks. Saved automatically in your browser.</p>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                {([
                  { id: 'light', label: 'Light Mode', desc: 'Clean bright workspace', icon: Sun },
                  { id: 'dark', label: 'Dark Mode', desc: 'Low-glare slate theme', icon: Moon },
                  { id: 'system', label: 'System Default', desc: 'Match OS preference', icon: Monitor },
                ] as { id: ThemePreference; label: string; desc: string; icon: any }[]).map(opt => {
                  const Icon = opt.icon;
                  const active = preference === opt.id;
                  return (
                    <button
                      key={opt.id}
                      type="button"
                      onClick={() => { setTheme(opt.id); setMsg(`Theme set to ${opt.label}.`); }}
                      className={`p-4 rounded-xl border-2 text-left transition ${
                        active ? 'border-indigo-600 bg-indigo-50/40' : 'border-slate-200 hover:border-slate-300'
                      }`}
                    >
                      <Icon className={`w-6 h-6 mb-2 ${active ? 'text-indigo-600' : 'text-slate-500'}`} />
                      <div className="font-semibold text-sm text-slate-900">{opt.label}</div>
                      <div className="text-xs text-slate-500 mt-0.5">{opt.desc}</div>
                    </button>
                  );
                })}
              </div>
            </div>
          )}

          {tab === 'notifications' && (
            <form onSubmit={handleSaveNotifs} className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-4">
              <div>
                <h2 className="text-base font-semibold text-slate-900">Notification Preferences</h2>
                <p className="text-sm text-slate-500">Stored in your account record in the database.</p>
              </div>
              <div className="divide-y divide-slate-100">
                {([
                  { key: 'notify_email', label: 'Email Notifications', desc: 'Receive summary alerts at your company email' },
                  { key: 'notify_claim_submission', label: 'Claim Submission Notifications', desc: 'Confirm when a claim is submitted' },
                  { key: 'notify_claim_approval', label: 'Claim Approval Notifications', desc: 'Notify when your claim is approved' },
                  { key: 'notify_claim_rejection', label: 'Claim Rejection Notifications', desc: 'Notify when a claim is rejected or needs info' },
                  { key: 'notify_account_activity', label: 'Account Activity Notifications', desc: 'Alerts for password changes and logins' },
                  { key: 'notify_admin_announcements', label: 'Admin Announcements', desc: 'Company policy updates and notices' },
                ] as const).map(item => (
                  <label key={item.key} className="py-3 flex items-center justify-between gap-4 cursor-pointer">
                    <div>
                      <div className="text-sm font-medium text-slate-900">{item.label}</div>
                      <div className="text-xs text-slate-500">{item.desc}</div>
                    </div>
                    <input
                      type="checkbox"
                      checked={notifs[item.key]}
                      onChange={e => { setNotifs({ ...notifs, [item.key]: e.target.checked }); setDirty(true); }}
                      className="w-4 h-4 accent-indigo-600"
                    />
                  </label>
                ))}
              </div>
              <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
                <button type="button" onClick={() => { setNotifs(notifInitial); setDirty(false); }} className="px-4 py-2 border border-slate-300 rounded-lg text-sm">Cancel</button>
                <button type="submit" disabled={saving} className="px-4 py-2 bg-indigo-600 text-white rounded-lg text-sm font-medium hover:bg-indigo-700 disabled:opacity-50">
                  {saving ? 'Saving...' : 'Save Changes'}
                </button>
              </div>
            </form>
          )}

          {tab === 'privacy' && (
            <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-4">
              <h2 className="text-base font-semibold text-slate-900">Privacy & Account Information</h2>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
                <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
                  <div className="text-xs text-slate-500">Assigned Role</div>
                  <div className="font-semibold text-slate-900 uppercase mt-0.5">{profileInitial.role}</div>
                </div>
                <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
                  <div className="text-xs text-slate-500">Account Status</div>
                  <div className="mt-1">
                    <span className={`px-2 py-0.5 rounded-full text-xs font-medium border ${STATUS_COLORS[profileInitial.account_status || 'APPROVED'] || 'bg-slate-100'}`}>
                      {profileInitial.account_status || 'APPROVED'}
                    </span>
                  </div>
                </div>
                <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
                  <div className="text-xs text-slate-500">Account Creation Date</div>
                  <div className="font-medium text-slate-900 mt-0.5">{profileInitial.registered_at || 'Seeded baseline account'}</div>
                </div>
                <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
                  <div className="text-xs text-slate-500">Last Login Date</div>
                  <div className="font-medium text-slate-900 mt-0.5">{profileInitial.last_login_at || 'Current session'}</div>
                </div>
              </div>
              <p className="text-xs text-slate-500">
                For security, role and account status changes can only be performed by an authorized administrator.
              </p>
            </div>
          )}

          {tab === 'company' && isAdmin && (
            <form onSubmit={handleSaveCompany} className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="text-base font-semibold text-slate-900">Company Settings (Admin Only)</h2>
                  <p className="text-sm text-slate-500">Stored centrally in the ClaimNetra database.</p>
                </div>
                {onNavigateTab && (
                  <button type="button" onClick={() => onNavigateTab('employees')} className="text-xs font-semibold text-indigo-600 hover:underline">
                    Open Employee Management →
                  </button>
                )}
              </div>

              <div className="flex items-center gap-4">
                {company.company_logo ? (
                  <img src={company.company_logo} alt="Company logo" className="w-14 h-14 rounded-lg object-contain border border-slate-200 bg-white p-1" />
                ) : (
                  <div className="w-14 h-14 rounded-lg bg-indigo-100 text-indigo-700 flex items-center justify-center font-bold">
                    <Building2 className="w-6 h-6" />
                  </div>
                )}
                <label className="inline-flex items-center gap-2 px-3 py-1.5 rounded-lg border border-slate-300 text-xs font-medium cursor-pointer hover:bg-slate-50">
                  <Upload className="w-3.5 h-3.5" /> Upload Logo
                  <input type="file" accept="image/*" className="hidden" onChange={e => handleImageUpload(e.target.files?.[0], url => setCompany(c => ({ ...c, company_logo: url })))} />
                </label>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
                <div>
                  <label className="block text-xs font-medium text-slate-500 mb-1">Company Name</label>
                  <input required className="w-full px-3 py-2 border border-slate-300 rounded-lg" value={company.company_name || ''} onChange={e => { setCompany({ ...company, company_name: e.target.value }); setDirty(true); }} />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-500 mb-1">Company Contact Email</label>
                  <input type="email" className="w-full px-3 py-2 border border-slate-300 rounded-lg" value={company.company_contact_email || ''} onChange={e => { setCompany({ ...company, company_contact_email: e.target.value }); setDirty(true); }} />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-500 mb-1">GSTIN</label>
                  <input className="w-full px-3 py-2 border border-slate-300 rounded-lg font-mono" value={company.company_gstin || ''} onChange={e => { setCompany({ ...company, company_gstin: e.target.value }); setDirty(true); }} />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-500 mb-1">Head Office</label>
                  <input className="w-full px-3 py-2 border border-slate-300 rounded-lg" value={company.company_head_office || ''} onChange={e => { setCompany({ ...company, company_head_office: e.target.value }); setDirty(true); }} />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-500 mb-1">Default Registration Approval Policy</label>
                  <select className="w-full px-3 py-2 border border-slate-300 rounded-lg bg-white" value={company.default_registration_approval || 'PENDING'} onChange={e => { setCompany({ ...company, default_registration_approval: e.target.value }); setDirty(true); }}>
                    <option value="PENDING">Require Admin Approval (PENDING)</option>
                    <option value="APPROVED">Auto-Approve (APPROVED)</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-500 mb-1">Default Currency</label>
                  <input className="w-full px-3 py-2 border border-slate-300 rounded-lg" value={company.currency || 'INR'} onChange={e => { setCompany({ ...company, currency: e.target.value }); setDirty(true); }} />
                </div>
              </div>

              <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
                <button type="button" onClick={() => { setCompany(companyInitial); setDirty(false); }} className="px-4 py-2 border border-slate-300 rounded-lg text-sm">Cancel</button>
                <button type="submit" disabled={saving} className="px-4 py-2 bg-indigo-600 text-white rounded-lg text-sm font-medium hover:bg-indigo-700 disabled:opacity-50">
                  {saving ? 'Saving...' : 'Save Changes'}
                </button>
              </div>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}

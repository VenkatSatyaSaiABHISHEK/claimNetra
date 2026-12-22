import axios from 'axios';

export interface AuthUser {
  id: string;
  name: string;
  email: string;
  phone?: string;
  department: string;
  designation: string;
  city: string;
  role: 'employee' | 'auditor';
  account_status?: string;
  registered_at?: string | null;
  last_login_at?: string | null;
  profile_picture?: string | null;
}

const TOKEN_KEY = 'claimnetra_token';
const USER_KEY = 'claimnetra_user';

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function getStoredUser(): AuthUser | null {
  try {
    const raw = localStorage.getItem(USER_KEY);
    return raw ? (JSON.parse(raw) as AuthUser) : null;
  } catch {
    return null;
  }
}

export function setStoredAuth(token: string, user: AuthUser): void {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearStoredAuth(): void {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

export const api = axios.create({
  baseURL: (import.meta as any).env?.VITE_API_URL || '/api',
  timeout: 30000,
});

api.interceptors.request.use((config) => {
  const token = getStoredToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err?.response?.status === 401 && !err.config?.url?.includes('/auth/login')) {
      clearStoredAuth();
      window.dispatchEvent(new Event('claimnetra:unauthorized'));
    }
    return Promise.reject(err);
  }
);

export const downloadAuthorizedFile = async (url: string, filename: string) => {
  const cleanUrl = url.startsWith('/api') ? url.slice(4) : url;
  const res = await api.get(cleanUrl, { responseType: 'blob' });
  const blobUrl = URL.createObjectURL(res.data);
  const a = document.createElement('a');
  a.href = blobUrl;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(blobUrl);
};

export const STATUS_COLORS: Record<string, string> = {
  'WITHIN POLICY': 'bg-emerald-50 text-emerald-700 border-emerald-200',
  'OVER LIMIT': 'bg-rose-50 text-rose-700 border-rose-200',
  'NEEDS INFO': 'bg-amber-50 text-amber-800 border-amber-200',
  'POSSIBLE DUPLICATE': 'bg-purple-50 text-purple-700 border-purple-200',
  'NOT REIMBURSABLE': 'bg-red-900/10 text-red-900 border-red-300',
  'APPROVED': 'bg-emerald-50 text-emerald-700 border-emerald-200',
  'REJECTED': 'bg-rose-50 text-rose-700 border-rose-200',
  'PENDING_MANAGER': 'bg-amber-50 text-amber-800 border-amber-200',
  'PENDING_FINANCE_HEAD': 'bg-purple-50 text-purple-700 border-purple-200',
  'NEEDS_INFO': 'bg-amber-50 text-amber-800 border-amber-200',
  'DRAFT': 'bg-slate-100 text-slate-700 border-slate-200',
  'LOW': 'bg-emerald-50 text-emerald-700 border-emerald-200',
  'MEDIUM': 'bg-amber-50 text-amber-800 border-amber-200',
  'HIGH': 'bg-rose-50 text-rose-700 border-rose-200',
  'PENDING': 'bg-amber-50 text-amber-800 border-amber-200',
  'DEACTIVATED': 'bg-slate-200 text-slate-700 border-slate-300',
};

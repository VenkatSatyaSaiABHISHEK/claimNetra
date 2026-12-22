import React, { useEffect, useState, useCallback } from 'react';
import {
  api, AuthUser, getStoredToken, getStoredUser, setStoredAuth, clearStoredAuth
} from './api';
import LoginPage from './pages/LoginPage';
import RegisterPage from './pages/RegisterPage';
import EmployeeDashboardPage from './pages/EmployeeDashboardPage';
import AuditorDashboardPage from './pages/AuditorDashboardPage';

function navigateTo(path: string, replace = false) {
  if (window.location.pathname === path) return;
  if (replace) {
    window.history.replaceState({}, '', path);
  } else {
    window.history.pushState({}, '', path);
  }
}

export default function App() {
  const [user, setUser] = useState<AuthUser | null>(() => getStoredUser());
  const [path, setPath] = useState<string>(() => window.location.pathname || '/');
  const [checkingAuth, setCheckingAuth] = useState<boolean>(() => Boolean(getStoredToken()));

  const syncPath = useCallback((nextPath: string, replace = false) => {
    navigateTo(nextPath, replace);
    setPath(nextPath);
  }, []);

  // Validate stored token with backend on initial load
  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      setCheckingAuth(false);
      return;
    }
    api.get('/auth/me')
      .then(res => {
        const freshUser = res.data as AuthUser;
        setStoredAuth(token, freshUser);
        setUser(freshUser);
      })
      .catch(() => {
        clearStoredAuth();
        setUser(null);
        syncPath('/login', true);
      })
      .finally(() => setCheckingAuth(false));
  }, [syncPath]);

  // Listen to browser back/forward
  useEffect(() => {
    const onPopState = () => setPath(window.location.pathname || '/');
    const onUnauthorized = () => {
      setUser(null);
      syncPath('/login', true);
    };
    window.addEventListener('popstate', onPopState);
    window.addEventListener('claimnetra:unauthorized', onUnauthorized);
    return () => {
      window.removeEventListener('popstate', onPopState);
      window.removeEventListener('claimnetra:unauthorized', onUnauthorized);
    };
  }, [syncPath]);

  // Protected route enforcement
  useEffect(() => {
    if (checkingAuth) return;
    if (!user) {
      if (path !== '/login' && path !== '/register') syncPath('/login', true);
      return;
    }
    const home = user.role === 'auditor' ? '/auditor/dashboard' : '/employee/dashboard';
    if (path === '/' || path === '/login' || path === '/register') {
      syncPath(home, true);
    } else if (path.startsWith('/auditor') && user.role !== 'auditor') {
      syncPath('/employee/dashboard', true);
    } else if (path.startsWith('/employee') && user.role !== 'employee') {
      syncPath('/auditor/dashboard', true);
    }
  }, [user, path, checkingAuth, syncPath]);

  const handleLoginSuccess = (loggedInUser: AuthUser, redirectTo: string) => {
    setUser(loggedInUser);
    syncPath(redirectTo, true);
  };

  const handleLogout = async () => {
    try {
      await api.post('/auth/logout');
    } catch {
      // proceed with client logout even if token already expired
    }
    clearStoredAuth();
    setUser(null);
    syncPath('/login', true);
  };

  if (checkingAuth) {
    return (
      <div className="min-h-screen bg-slate-50 flex items-center justify-center text-sm text-slate-500">
        Verifying your session...
      </div>
    );
  }

  if (!user) {
    if (path === '/register') {
      return <RegisterPage onGoToLogin={() => syncPath('/login')} />;
    }
    return <LoginPage onLoginSuccess={handleLoginSuccess} onGoToRegister={() => syncPath('/register')} />;
  }

  if (user.role === 'auditor') {
    return <AuditorDashboardPage user={user} onLogout={handleLogout} />;
  }

  return <EmployeeDashboardPage user={user} onLogout={handleLogout} />;
}

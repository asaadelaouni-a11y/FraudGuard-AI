import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import type { PropsWithChildren } from 'react';
import { ApiError, api } from './ui/data';
import type { Audit, Dashboard, Session } from './ui/data';

const services: Record<string, string> = {
  health: 'état du système', statistics: 'statistiques', budget: 'budget d’alertes',
  transactions: 'transactions', model: 'modèle actif',
};

const Auth = createContext<{
  session: Session | null;
  signIn: (session: Session) => void;
  signOut: () => void;
} | null>(null);

export default function App({ children }: PropsWithChildren) {
  const [session, setSession] = useState<Session | null>(null);
  const signOut = useCallback(() => setSession(null), []);
  useEffect(() => {
    if (!session) return;
    const expiry = setTimeout(signOut, session.expires_in * 1000);
    return () => clearTimeout(expiry);
  }, [session, signOut]);

  return <Auth.Provider value={{ session, signIn: setSession, signOut }}>{children}</Auth.Provider>;
}

export function useAuth() {
  const context = useContext(Auth);
  if (!context) throw new Error('Auth provider missing');
  return context;
}

function useWorkspaceData(token: string, signOut: () => void) {
  const [data, setData] = useState<Dashboard>({});
  const [audit, setAudit] = useState<Audit>();
  const [checking, setChecking] = useState(true);
  const [auditBusy, setAuditBusy] = useState(true);
  const [notice, setNotice] = useState('');
  const [auditError, setAuditError] = useState('');
  const [updated, setUpdated] = useState('');
  const mounted = useRef(false);
  const loadingDashboard = useRef(false);
  const loadingAudit = useRef(false);

  const refresh = useCallback(async () => {
    if (!mounted.current || loadingDashboard.current) return;
    loadingDashboard.current = true;
    setChecking(true);
    try {
      const result = await api<{ data: Dashboard; errors: string[] }>('dashboard', token);
      if (!mounted.current) return;
      setData(previous => ({ ...previous, ...result.data }));
      const unavailable = result.errors.map(name => services[name] ?? name);
      setNotice(unavailable.length
        ? `Certaines données peuvent être anciennes. Services concernés : ${unavailable.join(', ')}.`
        : result.data.health?.status !== 'healthy' ? 'L’état du système reste à confirmer.' : '');
      setUpdated(new Date().toLocaleTimeString('fr-FR'));
    } catch (error) {
      if (!mounted.current) return;
      if (error instanceof ApiError && error.status === 401) {
        signOut();
        return;
      }
      setNotice('Connexion au tableau de bord impossible. Les dernières données peuvent être anciennes.');
    } finally {
      loadingDashboard.current = false;
      if (mounted.current) setChecking(false);
    }
  }, [token, signOut]);

  const refreshAudit = useCallback(async () => {
    if (!mounted.current || loadingAudit.current) return;
    loadingAudit.current = true;
    setAuditBusy(true);
    try {
      const report = await api<Audit>('audit', token);
      if (!mounted.current) return;
      setAudit(report);
      setAuditError('');
    } catch (error) {
      if (!mounted.current) return;
      if (error instanceof ApiError && error.status === 401) {
        signOut();
        return;
      }
      setAuditError('Le service Flask n’a pas répondu. Le rapport peut être ancien.');
    } finally {
      loadingAudit.current = false;
      if (mounted.current) setAuditBusy(false);
    }
  }, [token, signOut]);

  useEffect(() => {
    mounted.current = true;
    void refresh();
    const timer = setInterval(() => void refresh(), 5000);
    return () => {
      mounted.current = false;
      clearInterval(timer);
    };
  }, [refresh]);

  return { data, checking, updated, notice, audit, auditBusy, auditError, refresh, refreshAudit };
}

const WorkspaceContext = createContext<ReturnType<typeof useWorkspaceData> | null>(null);

export function WorkspaceProvider({ token, signOut, children }: PropsWithChildren<{ token: string; signOut: () => void }>) {
  const workspace = useWorkspaceData(token, signOut);
  return <WorkspaceContext.Provider value={workspace}>{children}</WorkspaceContext.Provider>;
}

export function useWorkspace() {
  const context = useContext(WorkspaceContext);
  if (!context) throw new Error('Workspace provider missing');
  return context;
}
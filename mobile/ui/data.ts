// The local Android setup forwards this port to the Django gateway with ADB.
const BASE = 'http://127.0.0.1:8088/mobile/api';

export type Session = { token: string; username: string; expires_in: number };
export type Stats = {
  total_transactions: number;
  approved: number;
  blocked: number;
  held: number;
  total_amount: number;
  average_decision_latency_ms: number;
};
export type Budget = { daily_budget: number; alerts_today: number; remaining_alerts: number };
export type Transaction = {
  request_id: string;
  created_at: string;
  amount: number;
  risk_score: number;
  decision: string;
  alert_created: boolean;
  decision_latency_ms: number;
};
export type Dashboard = {
  health?: { status: string; database: string; version: string };
  statistics?: Stats;
  budget?: Budget;
  transactions?: Transaction[];
  model?: { algorithm: string; version: string; threshold: number };
};
export type AuditMetrics = { average_precision: number; recall: number; precision: number; alerts: number };
type Group = { count: number; fraud_count: number; recall: number; false_positive_rate: number; alert_rate: number };
export type Audit = {
  active_model: string;
  active_model_version: string;
  model_audit: {
    h2o: { metrics: AuditMetrics };
    interpretml: AuditMetrics;
    fairlearn: {
      overall: Group;
      by_group: Record<string, Group>;
      group_disparities: { recall: number };
      demographic_fairness_verified: boolean;
    };
  };
};

export class ApiError extends Error {
  constructor(public status: number) {
    super(`HTTP ${status}`);
  }
}

export async function api<T>(path: string, token?: string, payload?: object): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 12000);
  try {
    const headers: Record<string, string> = { Accept: 'application/json' };
    if (token) headers.Authorization = `Bearer ${token}`;
    if (payload) headers['Content-Type'] = 'application/json';
    const response = await fetch(`${BASE}/${path}/`, {
      method: payload ? 'POST' : 'GET', headers,
      body: payload ? JSON.stringify(payload) : undefined, signal: controller.signal,
    });
    if (!response.ok) throw new ApiError(response.status);
    return await response.json() as T;
  } finally {
    clearTimeout(timer);
  }
}

const numberFormats = new Map<number, Intl.NumberFormat>();
export function number(value?: number, digits = 0) {
  if (typeof value !== 'number' || !Number.isFinite(value)) return '—';
  let formatter = numberFormats.get(digits);
  if (!formatter) {
    formatter = new Intl.NumberFormat('fr-FR', { maximumFractionDigits: digits });
    numberFormats.set(digits, formatter);
  }
  return formatter.format(value);
}

export function unit(value: number | undefined, suffix: string, digits = 2) {
  return typeof value === 'number' && Number.isFinite(value) ? `${number(value, digits)} ${suffix}` : '—';
}

export function percent(value?: number, digits = 2) {
  return unit(value === undefined ? undefined : value * 100, '%', digits);
}

const dateFormat = new Intl.DateTimeFormat('fr-FR', { dateStyle: 'short', timeStyle: 'short' });
export function date(value: string) {
  const time = Date.parse(value);
  return Number.isFinite(time) ? dateFormat.format(time) : '—';
}

export const decisions = {
  APPROVED: { label: 'Autorisée', tone: 'green', icon: 'check' },
  BLOCKED: { label: 'Bloquée', tone: 'red', icon: 'blocked' },
  HOLD_BUDGET_EXHAUSTED: { label: 'En attente', tone: 'amber', icon: 'clock' },
} as const;

export function decision(code: string) {
  return decisions[code as keyof typeof decisions] ?? { label: code, tone: 'neutral', icon: 'info' } as const;
}

export function activity(rows: Transaction[]) {
  const times = rows.map(row => Date.parse(row.created_at)).filter(Number.isFinite);
  if (!times.length) return null;
  const first = Math.min(...times);
  const last = Math.max(...times);
  const buckets: number[] = Array(first === last ? 1 : 10).fill(0);
  const duration = Math.max(1, Math.ceil((last - first + 1) / buckets.length));
  for (const time of times) buckets[Math.floor((time - first) / duration)] += 1;
  return { buckets, first: date(new Date(first).toISOString()), last: date(new Date(last).toISOString()), total: times.length };
}
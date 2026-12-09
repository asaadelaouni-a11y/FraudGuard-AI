import React, { useCallback, useRef, useState } from 'react';
import type { PropsWithChildren } from 'react';
import { FlatList, KeyboardAvoidingView, Platform, Pressable, RefreshControl, ScrollView, StyleSheet, Text, TextInput, View, useWindowDimensions } from 'react-native';
import { useFocusEffect, router } from 'expo-router';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useAuth, useWorkspace } from '../App';
import { activity, ApiError, api, date, decision, number, percent, unit } from './data';
import type { AuditMetrics, Session, Transaction } from './data';
import { Action, Badge, Brand, Card, Icon, Line, Meter, Notice, Radar, Section, State, Tile, color, styles, tones } from './design';
import type { Glyph, Tone } from './design';

export function LoginScreen() {
  const { signIn } = useAuth();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [visible, setVisible] = useState(false);
  const [focused, setFocused] = useState<'username' | 'password'>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const passwordInput = useRef<TextInput>(null);
  const submitting = useRef(false);

  async function submit() {
    if (submitting.current || !username.trim() || !password) return;
    submitting.current = true;
    setBusy(true);
    setError('');
    try {
      const session = await api<Session>('login', undefined, { username: username.trim(), password });
      if (!session.token || !session.username || !Number.isFinite(session.expires_in)) throw new Error('Invalid session');
      setPassword('');
      signIn(session);
    } catch (failure) {
      const status = failure instanceof ApiError ? failure.status : undefined;
      setError(status === 401 || status === 400
        ? 'Identifiants invalides ou compte non autorisé.'
        : status === 429 ? 'Trop de tentatives. Réessayez dans une minute.'
          : 'Connexion au serveur impossible. Vérifiez Django et la connexion ADB.');
    } finally {
      submitting.current = false;
      setBusy(false);
    }
  }

  return <SafeAreaView style={styles.root}>
    <KeyboardAvoidingView style={styles.flex} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={local.login}>
        <Brand />
        <View style={local.loginHero}>
          <Radar />
          <Text style={local.heroEyebrow}>Espace analyste</Text>
          <Text style={local.loginHeroTitle}>Surveillance des transactions</Text>
        </View>
        <Card>
          <Text accessibilityRole="header" style={styles.title}>Connexion</Text>
          <Text style={styles.body}>Utilisez votre compte analyste pour accéder à la surveillance.</Text>
          <Text style={local.label}>Identifiant</Text>
          <View style={[local.field, focused === 'username' && local.fieldFocus]}>
            <Icon name="user" size={18} />
            <TextInput
              accessibilityLabel="Identifiant" autoCapitalize="none" autoCorrect={false} autoComplete="username"
              onFocus={() => setFocused('username')} onBlur={() => setFocused(undefined)}
              maxLength={150} onChangeText={setUsername} value={username} style={local.input}
              returnKeyType="next" onSubmitEditing={() => passwordInput.current?.focus()}
            />
          </View>
          <Text style={local.label}>Mot de passe</Text>
          <View style={[local.field, focused === 'password' && local.fieldFocus]}>
            <Icon name="lock" size={18} />
            <TextInput
              ref={passwordInput} accessibilityLabel="Mot de passe" secureTextEntry={!visible} autoCapitalize="none"
              onFocus={() => setFocused('password')} onBlur={() => setFocused(undefined)}
              autoCorrect={false} autoComplete="current-password" maxLength={256} onChangeText={setPassword}
              value={password} style={local.input} returnKeyType="go" onSubmitEditing={() => void submit()}
            />
            <Pressable accessibilityRole="button" accessibilityLabel={visible ? 'Masquer le mot de passe' : 'Afficher le mot de passe'}
              onPress={() => setVisible(previous => !previous)} style={local.reveal}>
              <Text style={local.link}>{visible ? 'Masquer' : 'Afficher'}</Text>
            </Pressable>
          </View>
          {error ? <Notice danger>{error}</Notice> : null}
          <Action label={busy ? 'Connexion…' : 'Se connecter'} icon="arrow" action={() => void submit()}
            disabled={!username.trim() || !password} busy={busy} />
        </Card>
        <View style={local.footer}><Icon name="lock" size={14} /><Text style={styles.small}>Accès réservé aux analystes</Text></View>
      </ScrollView>
    </KeyboardAvoidingView>
  </SafeAreaView>;
}

function PageHead({ title, detail, system = false }: { title: string; detail: string; system?: boolean }) {
  const { data, updated, notice } = useWorkspace();
  return <View style={local.pageHead}>
    {system && <Badge text={notice ? 'Service dégradé' : data.health?.status === 'healthy' ? 'Système opérationnel' : 'Vérification en cours'}
      tone={notice ? 'amber' : data.health?.status === 'healthy' ? 'green' : 'neutral'} />}
    <Text accessibilityRole="header" style={styles.title}>{title}</Text>
    <Text style={styles.body}>{detail}</Text>
    {system && updated ? <Text style={styles.small}>Dernier contrôle à {updated}</Text> : null}
    {system && notice ? <Notice>{notice}</Notice> : null}
  </View>;
}

function PageScroll({ children, audit = false }: PropsWithChildren<{ audit?: boolean }>) {
  const { checking, refresh, auditBusy, refreshAudit } = useWorkspace();
  const [pulling, setPulling] = useState(false);
  async function pull() {
    setPulling(true);
    try {
      await Promise.all(audit ? [refresh(), refreshAudit()] : [refresh()]);
    } finally {
      setPulling(false);
    }
  }

  return <ScrollView style={styles.root} contentContainerStyle={styles.content}
    refreshControl={<RefreshControl refreshing={pulling && (audit ? auditBusy || checking : checking)}
      onRefresh={() => void pull()} tintColor={color.blue} colors={[color.blue]} />}>
    {children}
  </ScrollView>;
}

function Metric({ label, value, icon, tone = 'blue' }: { label: string; value: string; icon: Glyph; tone?: Tone }) {
  return <View style={local.metric}>
    <Tile name={icon} tone={tone} />
    <Text style={local.metricValue}>{value}</Text>
    <Text style={local.metricLabel}>{label}</Text>
  </View>;
}

function Legend({ label, value, tone }: { label: string; value: number; tone: Tone }) {
  return <View style={local.legend}>
    <View style={[styles.dot, { backgroundColor: tones[tone].fill }]} />
    <Text style={[styles.small, styles.flex]}>{label}</Text>
    <Text style={styles.lineValue}>{number(value)}</Text>
  </View>;
}

export function HomeScreen() {
  const { data, checking, updated, notice, refresh } = useWorkspace();
  const { fontScale } = useWindowDimensions();
  const stats = data.statistics;
  const budget = data.budget;
  const model = data.model;
  const recent = data.transactions ? activity(data.transactions) : null;
  const peak = recent ? Math.max(...recent.buckets) : 0;
  const share = budget && budget.daily_budget > 0 ? Math.min(1, Math.max(0, budget.alerts_today / budget.daily_budget)) : 0;
  const firstLoad = checking && !updated && !notice;
  return <PageScroll>
    <PageHead title="Vue d’ensemble" detail="Décisions de fraude et capacité de traitement." system />
    <View style={local.hero}>
      <Radar compact />
      <View style={local.heroContent}>
        <Text style={local.heroTitle}>Surveillance des transactions</Text>
        <Pressable accessibilityRole="button" onPress={() => router.navigate('/history')}
          style={({ pressed }) => [local.heroAction, pressed && styles.faded]}>
          <Text style={local.heroLink}>Voir l’historique</Text><Icon name="arrow" tint={color.white} size={17} />
        </Pressable>
      </View>
    </View>
    {firstLoad ? <State title="Chargement des indicateurs" description="Récupération des dernières données." busy />
      : !stats && !budget && !model && !data.transactions
        ? <State title="Indicateurs indisponibles" description="Actualisez pour réessayer." retry={() => void refresh()} />
        : <>
          <View style={[local.metricGrid, fontScale > 1.4 && local.stacked]}>
            <Metric label="Transactions" value={number(stats?.total_transactions)} icon="list" />
            <Metric label="Autorisées" value={number(stats?.approved)} icon="check" tone="green" />
            <Metric label="Bloquées" value={number(stats?.blocked)} icon="blocked" tone="red" />
            <Metric label="En attente" value={number(stats?.held)} icon="clock" tone="amber" />
          </View>
          <Card>
            <Section title="Répartition des décisions" description="Historique complet" icon="chart" />
            {stats ? <>
              <Meter segments={[{ weight: stats.approved, tone: 'green' }, { weight: stats.blocked, tone: 'red' }, { weight: stats.held, tone: 'amber' }]} />
              <Legend label="Autorisées" value={stats.approved} tone="green" />
              <Legend label="Bloquées" value={stats.blocked} tone="red" />
              <Legend label="En attente" value={stats.held} tone="amber" />
            </> : <Text style={styles.body}>Répartition indisponible.</Text>}
            <Line label="Montant cumulé" value={number(stats?.total_amount, 2)} />
            <Line label="Latence moyenne avant stockage" value={unit(stats?.average_decision_latency_ms, 'ms')} />
          </Card>
          <Card>
            <Section title="Budget d’alertes" description="Journée UTC" icon="bell" />
            <Text style={local.metricValue}>{number(budget?.alerts_today)} <Text style={styles.body}>sur {number(budget?.daily_budget)} alertes</Text></Text>
            <View style={styles.meter} importantForAccessibility="no-hide-descendants">
              <View style={{ width: `${share * 100}%`, backgroundColor: color.blue }} />
            </View>
            <Line label="Alertes restantes" value={number(budget?.remaining_alerts)} />
          </Card>
          <Card>
            <Section title="Activité récente" description="100 dernières transactions au maximum" icon="chart" />
            {recent ? <View accessible accessibilityLabel={`${recent.total} transactions. Du ${recent.first} au ${recent.last}. Nombre par intervalle : ${recent.buckets.join(', ')}.`}>
              <View style={local.bars}>
                {recent.buckets.map((count, index) => <View key={index} style={[local.bar, { height: `${count / peak * 100}%` }]} />)}
              </View>
              <View style={local.axis}><Text style={styles.small}>{recent.first}</Text>{recent.last !== recent.first && <Text style={styles.small}>{recent.last}</Text>}</View>
            </View> : <Text style={styles.body}>Aucune activité datée à afficher.</Text>}
          </Card>
          <Card>
            <Section title="Modèle actif" icon="scan" />
            <Line label="Algorithme" value={model?.algorithm ?? '—'} />
            <Line label="Version" value={model?.version ?? data.health?.version ?? '—'} />
            <Line label="Seuil de décision" value={number(model?.threshold, 6)} />
            <Line label="PostgreSQL" value={data.health?.database === 'connected' ? 'Connecté' : data.health?.database ?? '—'} />
          </Card>
        </>}
    <Text style={styles.small}>FraudGuard-AI · Transactions simulées</Text>
  </PageScroll>;
}

const filters = [
  { value: '', label: 'Toutes' },
  { value: 'APPROVED', label: 'Autorisées' },
  { value: 'BLOCKED', label: 'Bloquées' },
  { value: 'HOLD_BUDGET_EXHAUSTED', label: 'En attente' },
];

function TransactionCard({ item, alert }: { item: Transaction; alert: boolean }) {
  const status = decision(item.decision);
  const risk = Number.isFinite(item.risk_score) ? Math.max(0, Math.min(1, item.risk_score)) : 0;
  return <Card>
    <View style={local.transactionTop}>
      <Tile name={status.icon} tone={status.tone} />
      <View style={styles.flex}><Text style={local.reference}>#{item.request_id.slice(0, 8)}</Text><Text style={styles.small}>{date(item.created_at)}</Text></View>
      <Badge text={status.label} tone={status.tone} />
    </View>
    <View style={local.amountRow}>
      <View><Text style={styles.small}>Montant</Text><Text style={local.amount}>{number(item.amount, 2)}</Text></View>
      <View style={local.risk}><Text style={styles.small}>Score du modèle</Text><Text style={local.amount}>{percent(item.risk_score)}</Text>
        <View style={local.scoreTrack} importantForAccessibility="no-hide-descendants">
          <View style={{ width: `${risk * 100}%`, height: '100%', backgroundColor: tones[status.tone].fill }} />
        </View>
      </View>
    </View>
    <Line label={alert ? 'Alerte enregistrée' : 'Alerte créée'} value={item.alert_created ? 'Oui' : 'Non'} />
    <Line label="Latence avant stockage" value={unit(item.decision_latency_ms, 'ms')} />
  </Card>;
}

export function TransactionsScreen({ alerts = false }: { alerts?: boolean }) {
  const { data, checking, notice, refresh } = useWorkspace();
  const [filter, setFilter] = useState('');
  const [pulling, setPulling] = useState(false);
  const transactions = data.transactions;
  const rows = transactions?.filter(item => alerts ? item.decision !== 'APPROVED' : !filter || item.decision === filter);
  const loading = !transactions && checking && !notice;
  async function pull() {
    setPulling(true);
    try {
      await refresh();
    } finally {
      setPulling(false);
    }
  }

  return <FlatList
    style={styles.root} contentContainerStyle={styles.content} data={rows ?? []}
    keyExtractor={item => item.request_id} renderItem={({ item }) => <TransactionCard item={item} alert={alerts} />}
    initialNumToRender={6}
    refreshControl={<RefreshControl refreshing={pulling && checking} onRefresh={() => void pull()} tintColor={color.blue} colors={[color.blue]} />}
    ListHeaderComponent={<View style={local.listHeader}>
      <PageHead title={alerts ? 'Alertes' : 'Historique'}
        detail={alerts ? 'Décisions bloquées ou en attente parmi les 100 dernières transactions.' : 'Consultez et filtrez les 100 dernières transactions.'} />
      {notice ? <Notice>{notice}</Notice> : null}
      {!alerts && <View style={local.filters}>
        {filters.map(option => <Pressable key={option.value} accessibilityRole="button"
          accessibilityState={{ selected: filter === option.value }}
          onPress={() => setFilter(option.value)} style={({ pressed }) => [local.chip, filter === option.value && local.chipActive, pressed && styles.faded]}>
          <Text style={[local.chipText, filter === option.value && styles.accent]}>{option.label}</Text>
        </Pressable>)}
      </View>}
      {rows && <Text style={styles.small}>{alerts
        ? `${number(rows.length)} décision(s) · ${number(rows.filter(row => row.alert_created).length)} alerte(s) créée(s)`
        : `${number(rows.length)} sur ${number(transactions?.length)} transactions récentes`}</Text>}
    </View>}
    ListEmptyComponent={loading
      ? <State title={alerts ? 'Chargement des alertes' : 'Chargement des transactions'} description="Récupération des dernières décisions." busy />
      : !rows ? <State title={alerts ? 'Alertes indisponibles' : 'Historique indisponible'} description="Actualisez pour réessayer." retry={() => void pull()} />
        : <State title={alerts ? 'Aucune décision à examiner' : 'Aucune transaction'} icon={alerts ? 'bell' : 'list'}
          description={filter ? 'Modifiez le filtre pour afficher d’autres décisions.' : 'Les nouvelles décisions apparaîtront ici.'} />}
  />;
}

function AuditModel({ name, metrics }: { name: string; metrics?: AuditMetrics }) {
  return <Card>
    <Section title={name} description="Modèle candidat · Jeu de validation" icon="chart" />
    <Line label="Average Precision" value={percent(metrics?.average_precision)} />
    <Line label="Recall" value={percent(metrics?.recall)} />
    <Line label="Precision" value={percent(metrics?.precision)} />
    <Line label="Alertes sur la validation" value={number(metrics?.alerts)} />
  </Card>;
}

const groups: Record<string, string> = { Low: 'Faible (0–50)', Medium: 'Moyen (>50–200)', High: 'Élevé (>200)' };

export function AuditScreen() {
  const { audit, auditBusy, auditError, refreshAudit } = useWorkspace();
  useFocusEffect(useCallback(() => { void refreshAudit(); }, [refreshAudit]));
  const reports = audit?.model_audit;
  const fair = reports?.fairlearn;
  const gap = fair?.group_disparities?.recall;
  return <PageScroll audit>
    <PageHead title="Audit IA" detail="Résultats de validation et performances par groupe de montants." />
    {auditError && audit ? <Notice>{auditError}</Notice> : null}
    {!audit ? auditBusy
      ? <State title="Chargement du rapport" description="Récupération de la validation historique." busy />
      : <State title="Service d’audit indisponible" description="Le service Flask n’a pas répondu." retry={() => void refreshAudit()} />
      : <>
        <Card>
          <Section title={audit.active_model} description="Modèle actif déclaré · Validation historique" icon="scan" />
          <Line label="Version" value={audit.active_model_version} />
          <Line label="Transactions historiques" value={number(fair?.overall?.count)} />
          <Line label="Recall global" value={percent(fair?.overall?.recall)} />
          <Line label="Écart maximal de recall" value={unit(gap === undefined ? undefined : gap * 100, 'points')} />
        </Card>
        <AuditModel name="H2O AutoML" metrics={reports?.h2o?.metrics} />
        <AuditModel name="InterpretML – EBM" metrics={reports?.interpretml} />
        <Card>
          <Section title="Performances par groupe" description="Fairlearn · Groupes de montants" icon="shield" />
          {Object.entries(fair?.by_group ?? {}).map(([name, group]) => <View key={name} style={local.auditGroup}>
            <Text accessibilityRole="header" style={local.label}>{groups[name] ?? name}</Text>
            <Line label="Transactions" value={number(group.count)} />
            <Line label="Fraudes réelles" value={number(group.fraud_count)} />
            <Line label="Recall" value={percent(group.recall)} />
            <Line label="Faux positifs" value={percent(group.false_positive_rate, 3)} />
            <Line label="Taux d’alertes" value={percent(group.alert_rate)} />
          </View>)}
          <Text style={styles.small}>L’audit porte sur les montants uniquement. L’équité démographique reste non évaluée.</Text>
        </Card>
      </>}
  </PageScroll>;
}

const local = StyleSheet.create({
  login: { flexGrow: 1, gap: 20, padding: 22, width: '100%', maxWidth: 490, justifyContent: 'center', alignSelf: 'center' },
  loginHero: { minHeight: 130, borderRadius: 18, padding: 17, justifyContent: 'center', overflow: 'hidden', backgroundColor: '#1C49B7' },
  heroEyebrow: { color: '#DBEAFE', fontSize: 13, fontWeight: '600', marginBottom: 5 },
  loginHeroTitle: { color: color.white, fontSize: 22, lineHeight: 26, fontWeight: '800', maxWidth: '69%', letterSpacing: -.65 },
  label: { color: color.ink, fontWeight: '700', fontSize: 13 },
  field: { flexDirection: 'row', alignItems: 'center', gap: 8, minHeight: 48, borderWidth: 1, borderRadius: 9, borderColor: '#CBD5E1', paddingHorizontal: 10, backgroundColor: '#FBFCFE' },
  fieldFocus: { borderColor: color.blue },
  input: { flex: 1, minWidth: 0, minHeight: 46, color: color.ink, fontSize: 15, paddingVertical: 9 },
  reveal: { minHeight: 44, justifyContent: 'center', paddingHorizontal: 2 },
  link: { color: '#1D4ED8', fontSize: 12, fontWeight: '700' },
  footer: { flexDirection: 'row', alignItems: 'center', gap: 6, justifyContent: 'center' },
  pageHead: { gap: 6 },
  hero: { minHeight: 115, borderRadius: 16, justifyContent: 'center', paddingHorizontal: 16, paddingVertical: 12, backgroundColor: '#1C49B7', overflow: 'hidden' },
  heroContent: { alignSelf: 'flex-start', maxWidth: '81%' },
  heroTitle: { fontSize: 21, letterSpacing: -.55, lineHeight: 25, fontWeight: '800', color: color.white },
  heroAction: { minHeight: 44, flexDirection: 'row', gap: 7, alignSelf: 'flex-start', alignItems: 'center' },
  heroLink: { fontSize: 13, fontWeight: '700', color: '#E0EDFF', flexShrink: 1 },
  metricGrid: { flexDirection: 'row', flexWrap: 'wrap', gap: 10 },
  metric: { flexGrow: 1, flexBasis: '46%', minWidth: 0, alignItems: 'flex-start', gap: 5, backgroundColor: color.white, padding: 12, borderRadius: 14, borderColor: color.border, borderWidth: 1 },
  stacked: { flexDirection: 'column' },
  metricValue: { color: color.ink, fontSize: 28, lineHeight: 34, fontVariant: ['tabular-nums'], fontWeight: '800', letterSpacing: -.9 },
  metricLabel: { color: '#475569', fontSize: 13, fontWeight: '600' },
  legend: { flexDirection: 'row', alignItems: 'center', gap: 7 },
  bars: { height: 88, flexDirection: 'row', alignItems: 'flex-end', gap: 5, backgroundColor: '#F5F8FD', borderBottomWidth: 1, borderColor: color.border, paddingHorizontal: 6 },
  bar: { flex: 1, backgroundColor: '#3B77F0', borderTopLeftRadius: 3, borderTopRightRadius: 3 },
  axis: { flexDirection: 'row', gap: 8, flexWrap: 'wrap', justifyContent: 'space-between', paddingTop: 5 },
  listHeader: { gap: 12 },
  filters: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 },
  chip: { alignItems: 'center', justifyContent: 'center', minHeight: 44, borderRadius: 10, paddingHorizontal: 10, borderColor: color.border, borderWidth: 1, backgroundColor: color.white },
  chipActive: { backgroundColor: '#EAF1FF', borderColor: '#AFC7FF' },
  chipText: { color: '#475569', fontSize: 12, fontWeight: '700' },
  transactionTop: { flexDirection: 'row', alignItems: 'center', gap: 9 },
  reference: { color: color.ink, fontWeight: '700', fontSize: 14 },
  amountRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: 9, marginTop: 4 },
  amount: { color: color.ink, fontWeight: '700', fontSize: 21, fontVariant: ['tabular-nums'], letterSpacing: -.45 },
  risk: { minWidth: 91 },
  scoreTrack: { height: 4, backgroundColor: '#EDF2F8', borderRadius: 9, overflow: 'hidden', marginTop: 3 },
  auditGroup: { padding: 10, borderRadius: 10, backgroundColor: color.background },
});

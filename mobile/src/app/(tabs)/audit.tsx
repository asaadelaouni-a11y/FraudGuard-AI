
import React, { useState, useEffect, useCallback } from 'react';
import {
  ScrollView, View, Text, Pressable,
  StyleSheet, ActivityIndicator
} from 'react-native';

import { useAuth } from '../../../App';
import { api, ApiError, percent, number } from '../../../ui/data';

type Report = Record<string, unknown>;

function format(value: unknown, key: string): string {
  if (typeof value === 'number') {
    if (/^(recall|precision|accuracy|f1|roc_auc|average_precision|coverage|false_positive_rate|alert_rate)$/i.test(key)) {
      return percent(value, 2);
    }
    return number(value, 6);
  }

  if (typeof value === 'boolean') {
    return value ? 'Oui' : 'Non';
  }

  return value == null ? '-' : String(value);
}

function Fields({ value, name = '' }: {
  value: unknown;
  name?: string;
}): React.ReactElement {

  if (Array.isArray(value)) {
    return <View style={{gap: 8}}>
      {value.map((item, i) =>
        <Fields key={i} value={item} name={name} />
      )}
    </View>;
  }

  if (value !== null && typeof value === 'object') {
    return <View style={s.group}>
      {Object.entries(value).map(([key, item]) =>
        <Fields key={key} value={item} name={key} />
      )}
    </View>;
  }

  return <View style={s.line}>
    <Text style={s.label}>
      {name.replace(/_/g, ' ')}
    </Text>
    <Text style={s.value}>{format(value, name)}</Text>
  </View>;
}

function Section({ title, value, note }: {
  title: string;
  value: unknown;
  note?: string;
}) {
  const [open, setOpen] = useState(false);

  return <View style={s.card}>
    <Pressable style={s.line}
      onPress={() => setOpen(!open)}>
      <Text style={s.heading}>{title}</Text>
      <Text style={s.heading}>{open ? '-' : '+'}</Text>
    </Pressable>

    {open && <>
      {!!note && <Text style={s.subtitle}>{note}</Text>}
      <Fields value={value} />
    </>}
  </View>;
}

function Metric({ title, value }: {
  title: string;
  value: unknown;
}) {
  return <View style={s.metric}>
    <Text style={s.subtitle}>{title}</Text>
    <Text style={s.metricValue}>
      {typeof value === 'number' ? percent(value) : '-'}
    </Text>
  </View>;
}

export default function SparkovAuditScreen() {
  const { session, signOut } = useAuth();
  const token = session?.token;

  const [report, setReport] = useState<Report | null>(null);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState('');

  const refresh = useCallback(async () => {
    if (!token) return;

    setBusy(true);
    setError('');

    try {
      const data = await api<Report>('audit/sparkov', token);

      if (
        data.model_name !== 'FraudGuard-Sparkov-LightGBM-6inputs'
        || !Array.isArray(data.features)
        || data.features.length !== 6
      ) {
        throw new Error('Invalid audit');
      }

      setReport(data);

    } catch (e) {
      if (e instanceof ApiError && e.status === 401) {
        signOut();
        return;
      }

      setReport(null);
      setError('Service Audit IA indisponible.');

    } finally {
      setBusy(false);
    }

  }, [token, signOut]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const validation = report?.validation as Report | undefined;
  const test = report?.test as Report | undefined;

  return <ScrollView contentContainerStyle={s.page}>

    <Text style={s.title}>Audit IA</Text>
    <Text style={s.subtitle}>
      LightGBM - Explicabilite et evaluation
    </Text>

    <Pressable style={s.button} disabled={busy}
      onPress={refresh}>
      <Text style={s.buttonText}>Actualiser le rapport</Text>
    </Pressable>

    {busy && <ActivityIndicator color="#2563EB" />}

    {!!error && <Text style={s.warning}>{error}</Text>}

    {report && <>

      <View style={s.card}>
        <Text style={s.heading}>
          LightGBM - 6 variables
        </Text>

        <Text style={s.subtitle}>
          Version : {String(report.model_version)}
        </Text>

        <Text style={s.subtitle}>
          Statut : {String(report.status)}
        </Text>

        <Text style={s.subtitle}>
          Dataset : {String(report.dataset)}
        </Text>

        <Text style={s.subtitle}>
          Type : {String(report.dataset_type)}
        </Text>

        <Text style={s.subtitle}>
          Seuil : {format(report.threshold, 'threshold')}
        </Text>
      </View>

      <View style={s.card}>
        <Text style={s.heading}>Performances du modele</Text>

        <View style={s.grid}>
          <Metric title="Recall validation"
            value={validation?.Recall} />
          <Metric title="Recall test"
            value={test?.Recall} />
          <Metric title="Precision test"
            value={test?.Precision} />
          <Metric title="ROC AUC test"
            value={test?.ROC_AUC} />
          <Metric title="F1 test"
            value={test?.F1} />
          <Metric title="Average Precision"
            value={test?.Average_Precision} />
        </View>

        {typeof test?.Recall === 'number' &&
          test.Recall < 0.8 &&
          <Text style={s.warning}>
            Objectif de recall de 80 % non atteint sur le test.
            Modele candidat.
          </Text>
        }

        {report.test_reused === true &&
          <Text style={s.warning}>
            Jeu de test reutilise : evaluation non independante
            de la selection precedente.
          </Text>
        }
      </View>

      <Section title="Validation"
        value={report.validation} />

      <Section title="Evaluation finale"
        value={report.test} />

      <Section title="SHAP - Importance globale"
        value={report.shap_global}
        note="Contribution des variables au score du modele." />

      <Section title="SHAP - Explication locale"
        value={report.shap_local}
        note="Contributions au score brut, en log-odds." />

      <Section title="LIME - Fidelite locale"
        value={report.lime}
        note="Un R2 faible limite la confiance dans cette explication." />

      <Section title="LIME - Contributions"
        value={report.lime_contributions} />

      <Section title="Fairlearn - Equite"
        value={report.fairlearn}
        note="Analyse des disparites sur des donnees synthetiques." />

      <Section title="InterpretML - EBM"
        value={report.interpretml} />

      <Section title="Comparaison des modeles"
        value={report.comparison} />

    </>}

  </ScrollView>;
}

const s = StyleSheet.create({
  page: {padding: 18, gap: 14, backgroundColor: '#F1F5F9'},
  title: {fontSize: 24, fontWeight: '800', color: '#0F172A'},
  heading: {fontSize: 16, fontWeight: '800', color: '#0F172A'},
  subtitle: {fontSize: 13, color: '#64748B'},
  card: {
    backgroundColor: '#FFFFFF', borderRadius: 16,
    borderWidth: 1, borderColor: '#E2E8F0',
    padding: 16, gap: 12
  },
  grid: {flexDirection: 'row', flexWrap: 'wrap', gap: 8},
  metric: {
    width: '48%', padding: 12, borderRadius: 10,
    backgroundColor: '#EFF6FF', gap: 6
  },
  metricValue: {
    color: '#1D4ED8', fontWeight: '800', fontSize: 22
  },
  line: {
    flexDirection: 'row', justifyContent: 'space-between',
    alignItems: 'center', gap: 10
  },
  group: {
    padding: 10, borderRadius: 8,
    backgroundColor: '#F8FAFC', gap: 8
  },
  label: {flex: 1, color: '#64748B', fontSize: 12},
  value: {
    flex: 1, color: '#0F172A', fontSize: 12,
    fontWeight: '600', textAlign: 'right'
  },
  button: {
    backgroundColor: '#2563EB', padding: 14,
    borderRadius: 10, alignItems: 'center'
  },
  buttonText: {color: '#FFFFFF', fontWeight: '700'},
  warning: {color: '#92400E', fontSize: 13}
});

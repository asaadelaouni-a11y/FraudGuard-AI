
import React, { useState } from 'react';
import {
  ScrollView, View, Text, TextInput,
  Pressable, StyleSheet, ActivityIndicator
} from 'react-native';
import { useAuth } from '../../../App';
import { api, ApiError, percent } from '../../../ui/data';

const categories = [
  'entertainment', 'food_dining', 'gas_transport',
  'grocery_net', 'grocery_pos', 'health_fitness',
  'home', 'kids_pets', 'misc_net', 'misc_pos',
  'personal_care', 'shopping_net', 'shopping_pos',
  'travel'
];

const days = [
  'Lun', 'Mar', 'Mer', 'Jeu', 'Ven', 'Sam', 'Dim'
];

const distances = ['0-50', '50-100', '100-200', '>200'];

const names: Record<string, string> = {
  amount: 'Montant',
  category: 'Categorie',
  hour: 'Heure',
  day_of_week: 'Jour',
  customer_age: 'Age du client',
  distance_band: 'Distance'
};

type Prediction = {
  risk_score: number;
  decision: string;
  inference_ms: number;
  distance_warning?: string;
  explanation?: {
    contributions: {
      feature: string;
      contribution: number;
    }[];
  };
};

export default function PredictScreen() {
  const { session, signOut } = useAuth();

  const [amount, setAmount] = useState('45.16');
  const [category, setCategory] = useState('grocery_pos');
  const [hour, setHour] = useState('7');
  const [day, setDay] = useState(4);
  const [age, setAge] = useState('38');
  const [distance, setDistance] = useState('50-100');
  const [expanded, setExpanded] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState<Prediction | null>(null);

  function reset() {
    setResult(null);
    setError('');
  }

  function example(fraud: boolean) {
    reset();
    setAmount(fraud ? '878.77' : '45.16');
    setCategory(fraud ? 'shopping_pos' : 'grocery_pos');
    setHour(fraud ? '22' : '7');
    setDay(fraud ? 3 : 4);
    setAge(fraud ? '69' : '38');
    setDistance(fraud ? '0-50' : '50-100');
    setExpanded(false);
  }

  async function predict() {
    if (!session || busy) return;
    reset();

    const a = Number(amount.replace(',', '.'));
    const h = Number(hour);
    const years = Number(age);

    if (
      !amount.trim() || !hour.trim() || !age.trim() ||
      !Number.isFinite(a) || a <= 0 ||
      !Number.isInteger(h) || h < 0 || h > 23 ||
      !Number.isInteger(years) || years <= 0 || years > 120
    ) {
      setError('Veuillez verifier les valeurs saisies.');
      return;
    }

    if (distance === '>200') {
      setError('Distance hors domaine : analyse manuelle requise.');
      return;
    }

    setBusy(true);

    try {
      const response = await api<Prediction>(
        'predict', session.token, {
          amount: a,
          category,
          hour: h,
          day_of_week: day,
          customer_age: years,
          distance_band: distance
        }
      );

      if (
        !Number.isFinite(response.risk_score) ||
        !Number.isFinite(response.inference_ms) ||
        !['NORMAL', 'FRAUD_SUSPECTED'].includes(response.decision)
      ) {
        throw new Error('Invalid prediction');
      }

      setResult(response);

    } catch (e) {
      if (e instanceof ApiError && e.status === 401) {
        signOut();
        return;
      }

      setError(
        e instanceof ApiError && e.status === 422
          ? 'Transaction invalide ou hors domaine.'
          : 'Service de prediction indisponible.'
      );
    } finally {
      setBusy(false);
    }
  }

  const suspicious = result?.decision === 'FRAUD_SUSPECTED';

  const contributions = [
    ...(result?.explanation?.contributions ?? [])
  ].sort(
    (a, b) => Math.abs(b.contribution) - Math.abs(a.contribution)
  );

  const max = Math.max(
    0.001,
    ...contributions.map(c => Math.abs(c.contribution))
  );

  function chip(
    label: string,
    selected: boolean,
    action: () => void
  ) {
    return (
      <Pressable key={label} disabled={busy}
        style={[s.chip, selected && s.selected]}
        onPress={action}>
        <Text style={s.value}>{label}</Text>
      </Pressable>
    );
  }

  return (
    <ScrollView contentContainerStyle={s.page}
      keyboardShouldPersistTaps="handled">

      <Text style={s.title}>Tester une transaction</Text>
      <Text style={s.subtitle}>LightGBM - 6 variables - SHAP</Text>
      <Text style={s.subtitle}>Mode demonstration</Text>

      <View style={s.row}>
        {chip('Exemple normal', false, () => example(false))}
        {chip('Exemple fraude', false, () => example(true))}
      </View>

      <View style={s.card}>

        <Text style={s.label}>Montant</Text>
        <TextInput style={s.input} value={amount}
          editable={!busy} keyboardType="decimal-pad"
          onChangeText={v => { reset(); setAmount(v); }} />

        <Text style={s.label}>Categorie</Text>
        <Pressable style={s.input} disabled={busy}
          onPress={() => setExpanded(!expanded)}>
          <Text style={s.value}>{category}  +</Text>
        </Pressable>

        {expanded && (
          <View style={s.row}>
            {categories.map(c =>
              chip(c, category === c, () => {
                reset();
                setCategory(c);
                setExpanded(false);
              })
            )}
          </View>
        )}

        <Text style={s.label}>Heure (0-23)</Text>
        <TextInput style={s.input} value={hour}
          editable={!busy} keyboardType="number-pad"
          onChangeText={v => { reset(); setHour(v); }} />

        <Text style={s.label}>Jour de la semaine</Text>
        <View style={s.row}>
          {days.map((d, i) =>
            chip(d, day === i, () => { reset(); setDay(i); })
          )}
        </View>

        <Text style={s.label}>Age du client</Text>
        <TextInput style={s.input} value={age}
          editable={!busy} keyboardType="number-pad"
          onChangeText={v => { reset(); setAge(v); }} />

        <Text style={s.label}>Distance domicile-commerce</Text>
        <View style={s.row}>
          {distances.map(d =>
            chip(d + ' km', distance === d, () => {
              reset();
              setDistance(d);
            })
          )}
        </View>

        {distance === '100-200' && (
          <Text style={s.warning}>
            Couverture partielle des distances par le dataset.
          </Text>
        )}

        <Pressable style={[s.button, busy && {opacity: 0.6}]}
          disabled={busy} onPress={predict}>
          {busy
            ? <ActivityIndicator color="#FFFFFF" />
            : <Text style={s.buttonText}>Analyser la transaction</Text>}
        </Pressable>

        {!!error && <Text style={s.error}>{error}</Text>}
      </View>

      {result && (
        <>
          <View style={s.card}>
            <Text style={s.label}>Score de fraude</Text>
            <Text style={[
              s.score,
              {color: suspicious ? '#DC2626' : '#15803D'}
            ]}>
              {percent(result.risk_score, 6)}
            </Text>

            <Text style={s.title}>
              {suspicious ? 'Fraude suspectee' : 'Transaction normale'}
            </Text>

            <Text style={s.subtitle}>
              Inference : {result.inference_ms.toFixed(2)} ms
            </Text>

            {!!result.distance_warning && (
              <Text style={s.warning}>{result.distance_warning}</Text>
            )}
          </View>

          <View style={s.card}>
            <Text style={s.title}>Explication SHAP</Text>
            <Text style={s.subtitle}>
              Rouge : augmente le risque.
              Vert : diminue le risque.
            </Text>

            {contributions.length === 0 && (
              <Text style={s.warning}>Explication indisponible.</Text>
            )}

            {contributions.map(c => (
              <View key={c.feature} style={{gap: 6}}>
                <View style={s.between}>
                  <Text style={s.value}>
                    {names[c.feature] ?? c.feature}
                  </Text>
                  <Text style={s.value}>
                    {c.contribution > 0 ? '+' : ''}
                    {c.contribution.toFixed(4)}
                  </Text>
                </View>

                <View style={s.track}>
                  <View style={{
                    height: 9,
                    borderRadius: 5,
                    width: `${Math.abs(c.contribution) / max * 100}%`,
                    backgroundColor:
                      c.contribution > 0 ? '#DC2626' : '#16A34A'
                  }} />
                </View>
              </View>
            ))}

            <Text style={s.subtitle}>
              Contributions au score brut du modele,
              en log-odds, et non en pourcentage.
            </Text>
          </View>
        </>
      )}
    </ScrollView>
  );
}

const s = StyleSheet.create({
  page: { padding: 18, gap: 14, backgroundColor: '#F1F5F9' },
  title: { fontSize: 20, fontWeight: '800', color: '#0F172A' },
  subtitle: { color: '#64748B', fontSize: 13 },
  card: {
    backgroundColor: '#FFFFFF', borderRadius: 16,
    borderWidth: 1, borderColor: '#E2E8F0',
    padding: 16, gap: 12
  },
  label: { fontWeight: '700', color: '#334155' },
  value: { color: '#334155', fontSize: 13 },
  input: {
    borderWidth: 1, borderColor: '#CBD5E1',
    borderRadius: 10, padding: 12,
    color: '#0F172A', minHeight: 46,
    justifyContent: 'center'
  },
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: 7 },
  between: {
    flexDirection: 'row', justifyContent: 'space-between'
  },
  chip: {
    padding: 10, borderWidth: 1, borderRadius: 9,
    borderColor: '#CBD5E1', backgroundColor: '#FFFFFF'
  },
  selected: {
    backgroundColor: '#DBEAFE', borderColor: '#2563EB'
  },
  button: {
    backgroundColor: '#2563EB', borderRadius: 12,
    padding: 16, alignItems: 'center'
  },
  buttonText: { color: '#FFFFFF', fontWeight: '800' },
  score: { fontSize: 34, fontWeight: '800' },
  error: { color: '#DC2626', fontWeight: '600' },
  warning: { color: '#92400E', fontSize: 13 },
  track: { height: 9, backgroundColor: '#E2E8F0', borderRadius: 5 }
});

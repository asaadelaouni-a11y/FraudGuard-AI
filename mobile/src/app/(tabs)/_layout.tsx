import React, { useState } from 'react';
import { Tabs } from 'expo-router';
import { Modal, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import type { ColorValue } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useAuth, WorkspaceProvider } from '../../../App';
import { Action, Brand, Card, Icon, Section, color, styles, tones } from '../../../ui/design';
import type { Glyph } from '../../../ui/design';

const tabs = [
  { route: 'index', title: 'Accueil', glyph: 'grid' },
  { route: 'history', title: 'Historique', glyph: 'list' },
  { route: 'alerts', title: 'Alertes', glyph: 'bell' },
  { route: 'audit', title: 'Audit IA', glyph: 'scan' },
] as const;

function TabIcon({ glyph, selected, tint }: { glyph: Glyph; selected: boolean; tint: ColorValue }) {
  return <View style={[local.tabIcon, selected && local.tabSelected]}><Icon name={glyph} tint={tint} size={21} /></View>;
}

export default function TabLayout() {
  const { session, signOut } = useAuth();
  const [account, setAccount] = useState(false);
  if (!session) return null;
  const initial = Array.from(session.username)[0]?.toUpperCase() ?? '';

  return <WorkspaceProvider token={session.token} signOut={signOut}>
    <SafeAreaView edges={['top', 'left', 'right']} style={local.workspace}>
      <View style={local.topbar}>
        <Brand compact />
        <Pressable accessibilityRole="button" accessibilityLabel={`Compte de ${session.username}`}
          onPress={() => setAccount(true)} style={({ pressed }) => [local.account, pressed && styles.faded]}>
          <View style={local.avatar}><Text style={local.initial}>{initial}</Text></View>
          <Icon name="chevron" size={15} />
        </Pressable>
      </View>
      <Tabs backBehavior="history" screenOptions={{
        headerShown: false,
        sceneStyle: { backgroundColor: color.background },
        tabBarStyle: local.tabBar,
        tabBarItemStyle: local.tabItem,
        tabBarActiveTintColor: tones.blue.ink,
        tabBarInactiveTintColor: '#475569',
        tabBarLabelStyle: local.tabLabel,
      }}>
        {tabs.map(({ route, title, glyph }) => <Tabs.Screen key={route} name={route} options={{
          title, tabBarAccessibilityLabel: title,
          tabBarIcon: ({ color: tint, focused }) => <TabIcon glyph={glyph} tint={tint} selected={focused} />,
        }} />)}
      </Tabs>
      <Modal transparent visible={account} animationType="none" onRequestClose={() => setAccount(false)} statusBarTranslucent>
        <SafeAreaView style={local.overlay}>
          <Pressable accessible={false} style={StyleSheet.absoluteFill} onPress={() => setAccount(false)} />
          <ScrollView contentContainerStyle={local.sheetWrap} keyboardShouldPersistTaps="handled">
            <View accessibilityViewIsModal>
              <Card>
                <Section title="Compte analyste" description={session.username} icon="user" />
                <Action label="Déconnexion" icon="logout" action={signOut} />
                <Action label="Fermer" action={() => setAccount(false)} secondary />
              </Card>
            </View>
          </ScrollView>
        </SafeAreaView>
      </Modal>
    </SafeAreaView>
  </WorkspaceProvider>;
}

const local = StyleSheet.create({
  workspace: { flex: 1, backgroundColor: color.white },
  topbar: { minHeight: 59, paddingHorizontal: 18, paddingVertical: 5, backgroundColor: color.white, borderBottomWidth: 1, borderBottomColor: color.border, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 12 },
  account: { minHeight: 48, flexDirection: 'row', alignItems: 'center', gap: 5, paddingLeft: 7 },
  avatar: { width: 33, height: 33, borderRadius: 18, backgroundColor: '#EAF1FF', alignItems: 'center', justifyContent: 'center' },
  initial: { color: tones.blue.ink, fontSize: 14, fontWeight: '800' },
  tabBar: { borderTopColor: color.border, backgroundColor: color.white, elevation: 0, paddingTop: 4 },
  tabItem: { minHeight: 48 },
  tabLabel: { fontSize: 11, fontWeight: '700' },
  tabIcon: { width: 45, height: 27, borderRadius: 8, justifyContent: 'center', alignItems: 'center' },
  tabSelected: { backgroundColor: '#EAF1FF' },
  overlay: { flex: 1, backgroundColor: 'rgba(15,23,42,.36)' },
  sheetWrap: { flexGrow: 1, justifyContent: 'flex-end', width: '100%', maxWidth: 490, alignSelf: 'center', padding: 18 },
});

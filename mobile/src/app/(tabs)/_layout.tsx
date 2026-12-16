
import React, { useState, useRef } from 'react';
import { Tabs, useRouter, usePathname } from 'expo-router';
import type { Href } from 'expo-router';

import {
  Animated, Modal, Pressable, ScrollView,
  StyleSheet, Text, View, useWindowDimensions
} from 'react-native';

import { SafeAreaView } from 'react-native-safe-area-context';
import { useAuth, WorkspaceProvider } from '../../../App';
import {
  Action, Brand, Card, Icon, Section,
  color, styles, tones
} from '../../../ui/design';

const tabs = [
  { route: 'index', title: "Vue d'ensemble", glyph: 'grid' },
  { route: 'history', title: 'Historique', glyph: 'list' },
  { route: 'alerts', title: 'Alertes', glyph: 'bell' },
  { route: 'predict', title: 'Tester une transaction', glyph: 'scan' },
  { route: 'audit', title: 'Audit IA', glyph: 'scan' },
] as const;

export default function TabLayout() {
  const { session, signOut } = useAuth();
  const router = useRouter();
  const pathname = usePathname();

  const [account, setAccount] = useState(false);
  const [menu, setMenu] = useState(false);

  const { width } = useWindowDimensions();
  const drawerWidth = Math.min(width * 0.84, 340);

  const animation = useRef(new Animated.Value(0)).current;

  function openMenu() {
    animation.setValue(0);
    setMenu(true);
  }

  function closeMenu(after?: () => void) {
    Animated.timing(animation, {
      toValue: 0,
      duration: 200,
      useNativeDriver: true
    }).start(({ finished }) => {
      if (finished) {
        setMenu(false);
        after?.();
      }
    });
  }

  function navigate(route: string) {
    closeMenu(() => {
      const href = route === 'index'
        ? '/(tabs)'
        : '/(tabs)/' + route;

      router.navigate(href as Href);
    });
  }

  if (!session) return null;

  const initial =
    Array.from(session.username)[0]?.toUpperCase() ?? '';

  return (
    <WorkspaceProvider token={session.token} signOut={signOut}>

      <SafeAreaView
        edges={['top', 'left', 'right', 'bottom']}
        style={s.workspace}>

        <View style={s.topbar}>

          <Pressable
            accessibilityRole="button"
            accessibilityLabel="Ouvrir le menu"
            onPress={openMenu}
            style={s.hamburger}>

            <View style={s.bar} />
            <View style={s.bar} />
            <View style={s.bar} />

          </Pressable>

          <View style={{flex: 1}}>
            <Brand compact />
          </View>

          <Pressable
            onPress={() => setAccount(true)}
            accessibilityLabel="Compte analyste"
            style={s.avatar}>

            <Text style={s.initial}>{initial}</Text>

          </Pressable>

        </View>

        <Tabs screenOptions={{
          headerShown: false,
          sceneStyle: {
            backgroundColor: color.background
          },
          tabBarStyle: { display: 'none' }
        }}>

          {tabs.map(({ route, title }) => (
            <Tabs.Screen
              key={route}
              name={route}
              options={{ title }}
            />
          ))}

        </Tabs>

        <Modal
          transparent
          visible={menu}
          animationType="none"
          statusBarTranslucent
          onRequestClose={() => closeMenu()}
          onShow={() => {
            Animated.timing(animation, {
              toValue: 1,
              duration: 250,
              useNativeDriver: true
            }).start();
          }}>

          <View style={s.overlay}>

            <Animated.View style={[
              StyleSheet.absoluteFill,
              {
                backgroundColor: '#0F172A',
                opacity: animation.interpolate({
                  inputRange: [0, 1],
                  outputRange: [0, 0.48]
                })
              }
            ]} />

            <Pressable
              style={StyleSheet.absoluteFill}
              onPress={() => closeMenu()}
              accessibilityLabel="Fermer le menu"
            />

            <Animated.View style={[
              s.drawer,
              {
                width: drawerWidth,
                transform: [{
                  translateX: animation.interpolate({
                    inputRange: [0, 1],
                    outputRange: [-drawerWidth, 0]
                  })
                }]
              }
            ]}>

              <SafeAreaView style={{flex: 1}}>

                <View style={s.drawerHeader}>

                  <Brand compact />

                  <Pressable
                    onPress={() => closeMenu()}
                    accessibilityLabel="Fermer"
                    style={s.close}>

                    <Text style={s.closeText}>?</Text>

                  </Pressable>

                </View>

                <Text style={s.caption}>
                  CENTRE DE SURVEILLANCE
                </Text>

                <ScrollView
                  contentContainerStyle={s.links}>

                  {tabs.map(({ route, title, glyph }) => {

                    const active = route === 'index'
                      ? pathname === '/'
                      : pathname === '/' + route;

                    return (
                      <Pressable
                        key={route}
                        accessibilityRole="button"
                        accessibilityState={{selected: active}}
                        onPress={() => navigate(route)}
                        style={[
                          s.link,
                          active && s.activeLink
                        ]}>

                        <Icon
                          name={glyph}
                          size={22}
                          tint={active
                            ? '#1D4ED8'
                            : '#475569'}
                        />

                        <Text style={[
                          s.linkText,
                          active && s.activeText
                        ]}>
                          {title}
                        </Text>

                      </Pressable>
                    );
                  })}

                </ScrollView>

                <View style={s.footer}>

                  <Text style={s.caption}>
                    COMPTE ANALYSTE
                  </Text>

                  <Text style={s.username}>
                    {session.username}
                  </Text>

                  <Pressable
                    style={s.link}
                    onPress={() => closeMenu(signOut)}>

                    <Icon
                      name="logout"
                      tint="#DC2626"
                      size={22}
                    />

                    <Text style={s.logout}>
                      Deconnexion
                    </Text>

                  </Pressable>

                  <Text style={s.version}>
                    FraudGuard-AI | LightGBM
                  </Text>

                </View>

              </SafeAreaView>

            </Animated.View>

          </View>

        </Modal>

        <Modal
          transparent
          visible={account}
          animationType="none"
          onRequestClose={() => setAccount(false)}>

          <SafeAreaView style={s.accountOverlay}>

            <Pressable
              style={StyleSheet.absoluteFill}
              onPress={() => setAccount(false)}
            />

            <ScrollView contentContainerStyle={s.sheetWrap}>

              <Card>
                <Section
                  title="Compte analyste"
                  description={session.username}
                  icon="user"
                />

                <Action
                  label="Deconnexion"
                  icon="logout"
                  action={signOut}
                />

                <Action
                  label="Fermer"
                  action={() => setAccount(false)}
                  secondary
                />
              </Card>

            </ScrollView>

          </SafeAreaView>

        </Modal>

      </SafeAreaView>

    </WorkspaceProvider>
  );
}

const s = StyleSheet.create({

  workspace: {
    flex: 1,
    backgroundColor: '#FFFFFF'
  },

  topbar: {
    minHeight: 62,
    paddingHorizontal: 14,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    backgroundColor: '#FFFFFF',
    borderBottomWidth: 1,
    borderBottomColor: '#E2E8F0'
  },

  hamburger: {
    width: 40,
    height: 44,
    justifyContent: 'center',
    alignItems: 'center',
    gap: 5
  },

  bar: {
    width: 23,
    height: 3,
    borderRadius: 3,
    backgroundColor: '#0F172A'
  },

  avatar: {
    width: 36,
    height: 36,
    borderRadius: 18,
    backgroundColor: '#EAF1FF',
    alignItems: 'center',
    justifyContent: 'center'
  },

  initial: {
    color: '#1D4ED8',
    fontSize: 15,
    fontWeight: '800'
  },

  overlay: {
    flex: 1
  },

  drawer: {
    height: '100%',
    backgroundColor: '#FFFFFF',
    elevation: 20,
    shadowColor: '#000000',
    shadowOpacity: 0.2,
    shadowRadius: 15
  },

  drawerHeader: {
    padding: 18,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between'
  },

  close: {
    width: 36,
    height: 40,
    justifyContent: 'center',
    alignItems: 'center'
  },

  closeText: {
    fontSize: 30,
    color: '#475569'
  },

  caption: {
    paddingHorizontal: 20,
    paddingVertical: 12,
    color: '#94A3B8',
    fontSize: 11,
    fontWeight: '800',
    letterSpacing: 1
  },

  links: {
    padding: 12,
    gap: 8
  },

  link: {
    minHeight: 58,
    paddingHorizontal: 14,
    flexDirection: 'row',
    alignItems: 'center',
    borderRadius: 10,
    gap: 14
  },

  activeLink: {
    backgroundColor: '#EAF1FF',
    borderLeftWidth: 4,
    borderLeftColor: '#2563EB'
  },

  linkText: {
    flex: 1,
    fontSize: 15,
    fontWeight: '600',
    color: '#334155'
  },

  activeText: {
    color: '#1D4ED8',
    fontWeight: '800'
  },

  footer: {
    padding: 12,
    borderTopWidth: 1,
    borderTopColor: '#E2E8F0'
  },

  username: {
    paddingHorizontal: 20,
    fontSize: 16,
    fontWeight: '700',
    color: '#0F172A'
  },

  logout: {
    color: '#DC2626',
    fontWeight: '700'
  },

  version: {
    textAlign: 'center',
    color: '#94A3B8',
    fontSize: 11,
    padding: 12
  },

  accountOverlay: {
    flex: 1,
    backgroundColor: 'rgba(15,23,42,0.36)'
  },

  sheetWrap: {
    flexGrow: 1,
    justifyContent: 'flex-end',
    padding: 18
  }

});

import React from 'react';
import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import App, { useAuth } from '../../App';
import { color } from '../../ui/design';

function Routes() {
  const { session } = useAuth();
  return <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: color.background }, animation: 'fade' }}>
    <Stack.Protected guard={!session}><Stack.Screen name="login" /></Stack.Protected>
    <Stack.Protected guard={Boolean(session)}><Stack.Screen name="(tabs)" /></Stack.Protected>
  </Stack>;
}

export default function RootLayout() {
  return <SafeAreaProvider><StatusBar style="dark" /><App><Routes /></App></SafeAreaProvider>;
}
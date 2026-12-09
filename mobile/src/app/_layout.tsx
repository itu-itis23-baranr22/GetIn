import { Stack } from 'expo-router';
import { AuthProvider } from '../auth/AuthProvider';
import { theme } from '../theme';

export default function RootLayout() {
  return (
    <AuthProvider>
      <Stack
        screenOptions={{
          headerStyle: { backgroundColor: theme.colors.surface },
          headerTintColor: theme.colors.foreground,
          contentStyle: { backgroundColor: theme.colors.background },
        }}
      >
        <Stack.Screen name="(tabs)" options={{ headerShown: false }} />
        <Stack.Screen name="privacy" options={{ title: 'Privacy notice' }} />
      </Stack>
    </AuthProvider>
  );
}

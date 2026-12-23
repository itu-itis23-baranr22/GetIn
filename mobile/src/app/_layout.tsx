import { Stack } from 'expo-router';
import { AuthProvider } from '../auth/AuthProvider';
import { PushRegistration } from '../components/PushRegistration';
import { theme } from '../theme';

/**
 * Kök yığın: alt sekmeler `(tabs)` grubunda; etkinlik ve profil ayrıntıları sekmelerin üzerine
 * geri tuşuyla açılır.
 */
export default function RootLayout() {
  return (
    <AuthProvider>
      <PushRegistration />
      <Stack
        screenOptions={{
          headerStyle: { backgroundColor: theme.colors.surface },
          headerTintColor: theme.colors.foreground,
          headerBackButtonDisplayMode: 'minimal',
          contentStyle: { backgroundColor: theme.colors.background },
        }}
      >
        <Stack.Screen name="(tabs)" options={{ headerShown: false, title: 'GetIn' }} />
        <Stack.Screen name="activity/[id]" options={{ title: 'Activity' }} />
        <Stack.Screen name="users/[id]" options={{ title: 'Profile' }} />
        <Stack.Screen name="listings/new" options={{ title: 'New activity' }} />
        <Stack.Screen name="listings/[id]/edit" options={{ title: 'Edit activity' }} />
        <Stack.Screen name="verify-student" options={{ title: 'Student verification' }} />
        <Stack.Screen name="notification-settings" options={{ title: 'Notification settings' }} />
        <Stack.Screen name="privacy" options={{ title: 'Privacy notice' }} />
      </Stack>
    </AuthProvider>
  );
}

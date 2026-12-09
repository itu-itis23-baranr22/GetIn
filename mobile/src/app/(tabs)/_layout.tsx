import { usePathname } from 'expo-router';
import { Tabs, TabList, TabSlot, TabTrigger } from 'expo-router/ui';
import { StatusBar, StyleSheet, Text } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { theme } from '../../theme';

const tabs = [
  { name: 'index', href: '/', label: 'Discover' },
  { name: 'my-activities', href: '/my-activities', label: 'My Activities' },
  { name: 'notifications', href: '/notifications', label: 'Notifications' },
  { name: 'profile', href: '/profile', label: 'Profile' },
] as const;

export default function TabLayout() {
  const pathname = usePathname();

  return (
    <SafeAreaView style={styles.layout}>
      <StatusBar barStyle="light-content" />
      <Tabs>
        <TabSlot />
        <TabList style={styles.bar} accessibilityRole="tablist">
          {tabs.map(({ name, href, label }) => {
            const selected = pathname === href;
            return (
              <TabTrigger key={name} name={name} href={href}
                accessibilityLabel={label} accessibilityRole="tab"
                accessibilityState={{ selected }} style={[styles.tab, selected && styles.activeTab]}>
                <Text style={[styles.label, selected && styles.activeLabel]}>{label}</Text>
              </TabTrigger>
            );
          })}
        </TabList>
      </Tabs>
    </SafeAreaView>
  );
}

const { colors, spacing, typography } = theme;
const styles = StyleSheet.create({
  layout: { flex: 1, backgroundColor: colors.background },
  bar: { backgroundColor: colors.surface, borderTopColor: colors.border, borderTopWidth: 1 },
  tab: {
    flex: 1, minHeight: 52, alignItems: 'center', justifyContent: 'center',
    paddingVertical: spacing.small, borderTopWidth: 3, borderTopColor: 'transparent',
  },
  activeTab: { borderTopColor: colors.accent },
  label: { fontSize: typography.label, color: colors.muted, textAlign: 'center' },
  activeLabel: { color: colors.accent, fontWeight: '700' },
});

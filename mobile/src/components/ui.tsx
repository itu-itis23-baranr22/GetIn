import type { ReactNode } from 'react';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View, type StyleProp, type ViewStyle } from 'react-native';
import { theme } from '../theme';

/** Ekranların kaydırılabilir gövdesi. */
export function Screen({ children, automaticallyAdjustKeyboardInsets }: {
  children: ReactNode;
  automaticallyAdjustKeyboardInsets?: boolean;
}) {
  return (
    <ScrollView
      style={styles.screen}
      contentContainerStyle={styles.content}
      automaticallyAdjustKeyboardInsets={automaticallyAdjustKeyboardInsets}
      keyboardShouldPersistTaps="handled"
    >
      {children}
    </ScrollView>
  );
}

export function Heading({ children }: { children: ReactNode }) {
  return <Text accessibilityRole="header" style={styles.heading}>{children}</Text>;
}

export function Body({ children, muted = false }: { children: ReactNode; muted?: boolean }) {
  return <Text style={[styles.body, muted && styles.muted]}>{children}</Text>;
}

/** Başlıklı kart; ekran okuyucuya başlık olarak bildirilir. */
export function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <View style={styles.section}>
      <Text accessibilityRole="header" style={styles.sectionTitle}>{title}</Text>
      {children}
    </View>
  );
}

export function Alert({ children }: { children: ReactNode }) {
  return (
    <View accessibilityRole="alert" style={styles.alert}>
      <Text style={styles.body}>{children}</Text>
    </View>
  );
}

export function Status({ children }: { children: ReactNode }) {
  return <Text accessibilityLiveRegion="polite" style={[styles.body, styles.muted]}>{children}</Text>;
}

export function Loading({ label }: { label: string }) {
  return (
    <View style={styles.row} accessibilityLabel={label}>
      <ActivityIndicator color={theme.colors.accent} />
      <Text style={[styles.body, styles.muted]}>{label}</Text>
    </View>
  );
}

type ButtonProps = {
  label: string;
  onPress: () => void;
  variant?: 'primary' | 'outline' | 'ghost';
  disabled?: boolean;
  selected?: boolean;
  accessibilityLabel?: string;
  style?: StyleProp<ViewStyle>;
};

export function Button({ label, onPress, variant = 'primary', disabled = false, selected, accessibilityLabel, style }: ButtonProps) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={accessibilityLabel ?? label}
      accessibilityState={{ disabled, selected }}
      disabled={disabled}
      onPress={onPress}
      style={({ pressed }) => [
        styles.button,
        variant === 'primary' && styles.primary,
        variant === 'outline' && styles.outline,
        disabled && styles.disabled,
        pressed && styles.pressed,
        style,
      ]}
    >
      <Text style={[styles.buttonLabel, variant !== 'primary' && styles.secondaryLabel]}>{label}</Text>
    </Pressable>
  );
}

const { colors, spacing, typography } = theme;
export const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.background },
  content: { padding: spacing.large, gap: spacing.medium },
  heading: { color: colors.foreground, fontFamily: typography.displayFamily, fontSize: 30 },
  body: { color: colors.foreground, fontSize: typography.body - 2, lineHeight: 22 },
  muted: { color: colors.muted },
  section: {
    gap: spacing.small + 4, padding: spacing.medium, borderRadius: 16,
    borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface,
  },
  sectionTitle: { color: colors.muted, fontSize: typography.label, fontWeight: '700', letterSpacing: 1.5, textTransform: 'uppercase' },
  alert: { padding: spacing.small + 4, borderRadius: 12, borderWidth: 1, borderColor: colors.accent, backgroundColor: '#3a1f19' },
  row: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: spacing.small },
  listItem: { gap: 6, paddingVertical: 10, borderTopWidth: 1, borderTopColor: colors.border },
  button: {
    minHeight: 44, paddingHorizontal: spacing.medium, borderRadius: 999,
    alignItems: 'center', justifyContent: 'center', alignSelf: 'flex-start',
  },
  primary: { backgroundColor: colors.accent },
  outline: { borderWidth: 1, borderColor: colors.border },
  disabled: { opacity: 0.5 },
  pressed: { opacity: 0.8 },
  buttonLabel: { color: colors.background, fontSize: 15, fontWeight: '700' },
  secondaryLabel: { color: colors.foreground },
  input: {
    minHeight: 48, paddingHorizontal: spacing.medium, paddingVertical: spacing.small + 4,
    borderRadius: 12, borderWidth: 1, borderColor: colors.border,
    backgroundColor: colors.background, color: colors.foreground, fontSize: 16,
  },
  label: { color: colors.foreground, fontSize: 15, fontWeight: '600' },
  fieldError: { color: colors.accent, fontSize: typography.label },
});

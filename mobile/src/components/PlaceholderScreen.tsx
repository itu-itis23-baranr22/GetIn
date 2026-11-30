import { ScrollView, StyleSheet, Text, View } from 'react-native';
import { theme } from '../theme';

type Props = { title: string; description: string };

export function PlaceholderScreen({ title, description }: Props) {
  return (
    <ScrollView style={styles.screen} contentContainerStyle={styles.content}>
      <Text style={styles.brand}>GetIn</Text>
      <View style={styles.section}>
        <Text accessibilityRole="header" style={styles.heading}>{title}</Text>
        <Text style={styles.body}>{description}</Text>
      </View>
    </ScrollView>
  );
}

const { colors, spacing, typography } = theme;
const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.background },
  content: { padding: spacing.large, gap: spacing.section },
  brand: { color: colors.accent, fontFamily: typography.displayFamily, fontSize: 24 },
  section: { gap: spacing.medium },
  heading: { color: colors.foreground, fontFamily: typography.displayFamily, fontSize: typography.heading },
  body: { color: colors.muted, fontSize: typography.body, lineHeight: 26 },
});

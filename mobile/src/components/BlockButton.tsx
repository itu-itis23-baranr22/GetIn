import { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { errorMessage } from '../api/client';
import { blockUser, unblockUser } from '../api/endpoints';
import { theme } from '../theme';
import { Alert, Body, Button, styles as ui } from './ui';

/**
 * Engelleme (US-40, FR-38): engellenen, engelleyenin ilanlarını keşifte görmez; iki taraf da
 * birbirinin etkinliğine istek gönderemez. Ortak katılımlar kalır. Engellemeden önce onay sorulur.
 */
export function BlockButton({ userId, displayName, blocked, onChange }: {
  userId: string;
  displayName: string;
  blocked: boolean;
  onChange: (blocked: boolean) => void;
}) {
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function run(next: boolean) {
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      await (next ? blockUser(userId) : unblockUser(userId));
      setConfirming(false);
      onChange(next);
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setBusy(false);
    }
  }

  if (blocked) {
    return (
      <View style={styles.box}>
        {error && <Alert>{error}</Alert>}
        <Body muted>{`You blocked ${displayName}.`}</Body>
        <Button variant="outline" label={busy ? 'Unblocking…' : 'Unblock'} accessibilityLabel={`Unblock ${displayName}`}
          disabled={busy} onPress={() => run(false)} />
      </View>
    );
  }

  if (!confirming) {
    return <Button variant="outline" label={`Block ${displayName}`} onPress={() => setConfirming(true)} />;
  }

  return (
    <View style={[styles.box, styles.confirm]}>
      {error && <Alert>{error}</Alert>}
      <Body>
        {`Block ${displayName}? They will not see your activities in discovery, and neither of you can request to join the other’s activities. Activities you already share are not affected.`}
      </Body>
      <View style={ui.row}>
        <Button label={busy ? 'Blocking…' : 'Yes, block'} disabled={busy} onPress={() => run(true)} />
        <Button variant="ghost" label="Cancel" disabled={busy} onPress={() => setConfirming(false)} />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  box: { gap: theme.spacing.small },
  confirm: { padding: theme.spacing.medium, borderRadius: 12, borderWidth: 1, borderColor: theme.colors.border },
});

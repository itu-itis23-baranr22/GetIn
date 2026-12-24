import { useState } from 'react';
import { View } from 'react-native';
import { errorMessage } from '../../api/client';
import { getMyBlocks, unblockUser } from '../../api/endpoints';
import type { UserSummary } from '../../api/types';
import { useAuth } from '../../auth/AuthProvider';
import { DeleteAccount } from '../../components/DeleteAccount';
import { LoginForm } from '../../components/LoginForm';
import { Person, TrustBadge } from '../../components/Person';
import { StudentVerification } from '../../components/StudentVerification';
import { ProfileEditor } from '../../components/ProfileEditor';
import { ProfilePhoto } from '../../components/ProfilePhoto';
import { RegisterForm } from '../../components/RegisterForm';
import { Alert, Body, Button, Heading, Loading, Screen, Section, Status, styles as ui } from '../../components/ui';
import { useLoad } from '../../components/useLoad';

/** Engellediğim kullanıcılar ve engeli kaldırma (US-40). */
function BlockedUsers({ userId }: { userId: string }) {
  const blocks = useLoad(userId, getMyBlocks);
  const [busyFor, setBusyFor] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  if (!blocks.value) return <Loading label="Loading blocked users…" />;
  if (blocks.value.kind === 'error') {
    return (
      <Section title="Blocked users">
        <Alert>{blocks.value.message}</Alert>
      </Section>
    );
  }
  const page = blocks.value.data;

  async function unblock(user: UserSummary) {
    if (busyFor) return;
    setBusyFor(user.id);
    setError(null);
    try {
      await unblockUser(user.id);
      blocks.set({
        kind: 'ok',
        data: { ...page, totalItems: page.totalItems - 1, items: page.items.filter((item) => item.id !== user.id) },
      });
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setBusyFor(null);
    }
  }

  return (
    <Section title="Blocked users">
      {error && <Alert>{error}</Alert>}
      {page.items.length === 0 ? (
        <Body muted>You have not blocked anyone.</Body>
      ) : (
        page.items.map((user) => (
          <View key={user.id} style={ui.row}>
            <Person user={user} />
            <Button variant="outline" label={busyFor === user.id ? 'Unblocking…' : 'Unblock'}
              accessibilityLabel={`Unblock ${user.displayName}`} disabled={busyFor !== null}
              onPress={() => unblock(user)} />
          </View>
        ))
      )}
    </Section>
  );
}

export default function Profile() {
  const { user, signOut } = useAuth();
  const [registering, setRegistering] = useState(false);
  const [editing, setEditing] = useState(false);
  const [sessionError, setSessionError] = useState(false);
  const [deleted, setDeleted] = useState(false);

  // Yeniden giriş yapılınca "hesap silindi" bildirimi kalkar (render sırasında durum ayarı).
  if (user && deleted) setDeleted(false);

  if (!user) {
    return (
      <Screen>
        <Heading>Profile</Heading>
        {deleted && <Status>Your account has been deleted.</Status>}
        {sessionError && <Alert>Could not remove the saved session from this device.</Alert>}
        {registering
          ? <RegisterForm openSignIn={() => setRegistering(false)} />
          : <LoginForm openRegistration={() => setRegistering(true)} />}
      </Screen>
    );
  }
  return (
    <Screen>
      <Heading>Profile</Heading>
      <Section title={user.displayName}>
        <ProfilePhoto user={user} />
        <Body muted>{user.email}</Body>
        {user.bio && <Body>{user.bio}</Body>}
        {user.interests.map((interest) => (
          <Body key={interest.categoryId}>{interest.categoryName} · {interest.experienceLevel}</Body>
        ))}
        <TrustBadge trust={user.trust} />
        {!editing && <Button variant="outline" label="Edit profile" onPress={() => setEditing(true)} />}
      </Section>
      {editing && <ProfileEditor user={user} close={() => setEditing(false)} />}
      <StudentVerification />
      <BlockedUsers userId={user.id} />
      <Button variant="outline" label="Sign out" onPress={() => {
        setEditing(false);
        setRegistering(false);
        setSessionError(false);
        void signOut().catch(() => setSessionError(true));
      }} />
      <DeleteAccount onDeleted={() => {
        setEditing(false);
        setRegistering(false);
        setSessionError(false);
        setDeleted(true);
      }} />
    </Screen>
  );
}

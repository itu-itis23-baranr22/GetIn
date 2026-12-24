import { useLocalSearchParams } from 'expo-router';
import { getProfile } from '../../api/endpoints';
import { useAuth } from '../../auth/AuthProvider';
import { Avatar } from '../../components/Avatar';
import { BlockButton } from '../../components/BlockButton';
import { LoginForm } from '../../components/LoginForm';
import { TrustBadge } from '../../components/Person';
import { ReportButton } from '../../components/ReportButton';
import { Alert, Body, Heading, Loading, Screen, Section } from '../../components/ui';
import { useLoad } from '../../components/useLoad';

/** Herkese açık profil: güven puanı, sık iptal uyarısı ve engelleme (US-25, US-40, US-42). */
export default function UserScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { user } = useAuth();
  if (!user) {
    return (
      <Screen>
        <LoginForm />
      </Screen>
    );
  }
  // Oturum değişince engelleme durumu değişir; `key` ile baştan yüklenir.
  return <UserProfile key={user.id} id={id} myId={user.id} />;
}

function UserProfile({ id, myId }: { id: string; myId: string }) {
  const profile = useLoad(id, () => getProfile(id));

  if (!profile.value) {
    return (
      <Screen>
        <Loading label="Loading profile…" />
      </Screen>
    );
  }
  if (profile.value.kind === 'error') {
    return (
      <Screen>
        <Alert>{profile.value.message}</Alert>
      </Screen>
    );
  }

  const data = profile.value.data;
  const isMe = data.id === myId;
  return (
    <Screen automaticallyAdjustKeyboardInsets={!isMe}>
      <Avatar name={data.displayName} photoUrl={data.photoUrl} size={96} />
      <Heading>{data.displayName}</Heading>
      {data.verifiedStudent && <Body muted>{`Verified student · ${data.verifiedStudent.universityName}`}</Body>}
      <Section title="Trust">
        <TrustBadge trust={data.trust} />
        <Body muted>
          {data.trust.isNewMember
            ? 'The score shows after at least three ratings.'
            : `Based on ${data.trust.ratingCount} ratings from past activities.`}
        </Body>
      </Section>
      {data.bio && (
        <Section title="About">
          <Body>{data.bio}</Body>
        </Section>
      )}
      {data.interests.length > 0 && (
        <Section title="Interests">
          {data.interests.map((interest) => (
            <Body key={interest.categoryId}>{`${interest.categoryName} · ${interest.experienceLevel}`}</Body>
          ))}
        </Section>
      )}
      {!isMe && (
        <BlockButton
          userId={data.id}
          displayName={data.displayName}
          blocked={data.isBlockedByMe}
          onChange={(blocked) => profile.set({ kind: 'ok', data: { ...data, isBlockedByMe: blocked } })}
        />
      )}
      {!isMe && <ReportButton targetType="user" targetId={data.id} />}
    </Screen>
  );
}

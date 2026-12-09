import { useState } from 'react';
import { useAuth } from '../../auth/AuthProvider';
import { LoginForm } from '../../components/LoginForm';
import { ProfileEditor } from '../../components/ProfileEditor';
import { RegisterForm } from '../../components/RegisterForm';
import { Alert, Body, Button, Heading, Screen, Section } from '../../components/ui';

export default function Profile() {
  const { user, signOut } = useAuth();
  const [registering, setRegistering] = useState(false);
  const [editing, setEditing] = useState(false);
  const [sessionError, setSessionError] = useState(false);

  if (!user) {
    return (
      <Screen>
        <Heading>Profile</Heading>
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
        <Body muted>{user.email}</Body>
        {user.bio && <Body>{user.bio}</Body>}
        {user.interests.map((interest) => (
          <Body key={interest.categoryId}>{interest.categoryName} · {interest.experienceLevel}</Body>
        ))}
        {!editing && <Button variant="outline" label="Edit profile" onPress={() => setEditing(true)} />}
      </Section>
      {editing && <ProfileEditor user={user} close={() => setEditing(false)} />}
      <Button variant="outline" label="Sign out" onPress={() => {
        setEditing(false);
        setRegistering(false);
        setSessionError(false);
        void signOut().catch(() => setSessionError(true));
      }} />
    </Screen>
  );
}

import { useLocalSearchParams, useRouter } from 'expo-router';
import { useEffect, useRef, useState } from 'react';
import { errorMessage, problemCode } from '../api/client';
import { confirmStudentVerification } from '../api/endpoints';
import { useAuth } from '../auth/AuthProvider';
import { StudentVerification } from '../components/StudentVerification';
import { Alert, Body, Button, Heading, Loading, Screen, Status } from '../components/ui';

type Result = { kind: 'confirming' } | { kind: 'done'; university: string } | { kind: 'error'; message: string };

/**
 * Öğrenci doğrulama (US-07). `getin://verify-student?token=…` ile açılırsa linki onaylar; giriş
 * gerekmez (link başka bir cihazda açılabilir). Token yoksa okul e-postası formunu gösterir.
 */
export default function VerifyStudentScreen() {
  const { token } = useLocalSearchParams<{ token?: string }>();
  if (token) return <ConfirmLink token={token} />;
  return (
    <Screen>
      <Heading>Verify your student status</Heading>
      <StudentVerification />
    </Screen>
  );
}

function ConfirmLink({ token }: { token: string }) {
  const { user, refreshUser } = useAuth();
  const router = useRouter();
  const [result, setResult] = useState<Result>({ kind: 'confirming' });
  const started = useRef(false);

  useEffect(() => {
    // Token tek kullanımlık: yeniden render'da ikinci kez gönderilmesin.
    if (started.current) return;
    started.current = true;
    confirmStudentVerification(token)
      .then((verification) => {
        setResult({ kind: 'done', university: verification.verifiedStudent.universityName });
        void refreshUser().catch(() => undefined);
      })
      .catch((caught: unknown) => setResult({
        kind: 'error',
        message: problemCode(caught) === 'VERIFICATION_TOKEN_INVALID'
          ? 'This link has expired, was already used, or a newer link was sent. Request a new one.'
          : errorMessage(caught),
      }));
  }, [token, refreshUser]);

  return (
    <Screen>
      <Heading>Verify your student status</Heading>
      {result.kind === 'confirming' && <Loading label="Confirming your link…" />}
      {result.kind === 'done' && <Status>{`✓ You are now a verified student of ${result.university}.`}</Status>}
      {result.kind === 'error' && (
        <>
          <Alert>{result.message}</Alert>
          {user ? (
            <Button variant="outline" label="Request a new link" onPress={() => router.replace('/verify-student')} />
          ) : (
            <Body muted>Sign in on the Profile tab to request a new link.</Body>
          )}
        </>
      )}
    </Screen>
  );
}

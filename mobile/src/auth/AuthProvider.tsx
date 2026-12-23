import { deleteItemAsync, getItemAsync, setItemAsync } from 'expo-secure-store';
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { setAccessToken, setUnauthorizedHandler } from '../api/client';
import { deleteMe, getMe, login, logout, register, updateMe } from '../api/endpoints';
import type { CurrentUser, RegisterRequest, TokenResponse, UpdateProfileRequest } from '../api/types';
import { Alert, Button, Loading, Screen } from '../components/ui';
import { discardPushToken, forgetPushToken } from '../push';

type AuthValue = {
  user: CurrentUser | null;
  signIn: (email: string, password: string) => Promise<void>;
  signUp: (data: RegisterRequest) => Promise<void>;
  signOut: () => Promise<void>;
  /** Hesabı şifreyle onaylayıp siler (US-06) ve bu cihazdaki oturumu kapatır. Hata olursa oturum açık kalır. */
  deleteAccount: (password: string) => Promise<void>;
  saveProfile: (data: UpdateProfileRequest) => Promise<void>;
  /** Profili sunucudan yeniden okur (ör. doğrulama linki başka cihazda açıldıktan sonra). */
  refreshUser: () => Promise<void>;
  /** Yanıttan gelen değişikliği oturumdaki kullanıcıya yazar. */
  updateUser: (update: (current: CurrentUser) => CurrentUser) => void;
};

const AuthContext = createContext<AuthValue | null>(null);
const SESSION_KEY = 'getin.accessToken';

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<CurrentUser | null>(null);
  const [startup, setStartup] = useState<'loading' | 'ready' | 'error'>('loading');
  const [attempt, setAttempt] = useState(0);
  const token = useRef<string | null>(null);
  const storage = useRef(Promise.resolve());

  const persist = useCallback((value: string | null) => {
    const pending = storage.current.then(() =>
      value === null ? deleteItemAsync(SESSION_KEY) : setItemAsync(SESSION_KEY, value),
    );
    storage.current = pending.catch(() => undefined);
    return pending;
  }, []);

  const clear = useCallback(() => {
    token.current = null;
    setAccessToken(null);
    setUser(null);
    return persist(null);
  }, [persist]);

  useEffect(() => {
    let active = true;
    setUnauthorizedHandler(() => {
      void clear().catch(() => undefined);
    });

    async function restore() {
      try {
        const stored = await getItemAsync(SESSION_KEY);
        if (!active) return;
        if (stored) {
          token.current = stored;
          setAccessToken(stored);
          try {
            const profile = await getMe();
            if (active && token.current === stored) setUser(profile);
          } catch (error) {
            // The API client clears an expired or suspended session. Keep the
            // stored session on a network failure so the user can retry.
            if (token.current !== null) throw error;
          }
        }
        if (active) setStartup('ready');
      } catch {
        if (active) {
          token.current = null;
          setAccessToken(null);
          setStartup('error');
        }
      }
    }

    void restore();
    return () => {
      active = false;
      token.current = null;
      setUnauthorizedHandler(null);
      setAccessToken(null);
    };
  }, [attempt, clear]);

  const startSession = useCallback(async (session: TokenResponse) => {
    await persist(session.accessToken);
    token.current = session.accessToken;
    setAccessToken(session.accessToken);
    setUser(session.user);
  }, [persist]);

  const signIn = useCallback(async (email: string, password: string) => {
    await startSession(await login({ email, password }));
  }, [startSession]);

  const signUp = useCallback(async (data: RegisterRequest) => {
    await startSession(await register(data));
  }, [startSession]);

  const signOut = useCallback(async () => {
    // Capture the authorization before clearing the local session.
    // Bu cihazın push token'ı da silinir; çıkış yapan hesaba push gitmesin.
    void forgetPushToken().catch(() => undefined);
    void logout().catch(() => undefined);
    await clear();
  }, [clear]);

  const deleteAccount = useCallback(async (password: string) => {
    const currentToken = token.current;
    await deleteMe(password);
    // İstek sürerken oturum değiştiyse (ör. 401 ile kapandıysa) yeni oturuma dokunma.
    if (token.current !== currentToken) return;
    discardPushToken();
    // Token sunucuda artık geçersiz; cihazdan silinemezse bir sonraki açılışta 401 ile temizlenir.
    await clear().catch(() => undefined);
  }, [clear]);

  const saveProfile = useCallback(async (data: UpdateProfileRequest) => {
    const currentToken = token.current;
    const profile = await updateMe(data);
    if (token.current === currentToken) setUser(profile);
  }, []);

  const refreshUser = useCallback(async () => {
    const currentToken = token.current;
    if (currentToken === null) return;
    const profile = await getMe();
    if (token.current === currentToken) setUser(profile);
  }, []);

  const updateUser = useCallback((update: (current: CurrentUser) => CurrentUser) => {
    setUser((current) => (current ? update(current) : current));
  }, []);

  const value = useMemo(
    () => ({ user, signIn, signUp, signOut, deleteAccount, saveProfile, refreshUser, updateUser }),
    [user, signIn, signUp, signOut, deleteAccount, saveProfile, refreshUser, updateUser],
  );
  if (startup === 'loading') return <Screen><Loading label="Restoring session…" /></Screen>;
  if (startup === 'error') {
    return (
      <Screen>
        <Alert>Could not restore your session. Try again.</Alert>
        <Button label="Try again" onPress={() => {
          setStartup('loading');
          setAttempt((value) => value + 1);
        }} />
      </Screen>
    );
  }
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error('useAuth must be used inside AuthProvider');
  return value;
}

import { useRouter } from 'expo-router';
import { getRecommendations } from '../api/endpoints';
import type { CurrentUser, RecommendationBasis } from '../api/types';
import { useAuth } from '../auth/AuthProvider';
import { ListingCard } from './ListingCard';
import { Body, Button, Loading, Section } from './ui';
import { useLoad } from './useLoad';

const BASIS_LABEL: Record<RecommendationBasis, string> = {
  interests: 'Based on your interests',
  interests_and_history: 'Based on your interests and past activities',
};

function interestsKey(user: CurrentUser): string {
  return `${user.id}|${user.interests.map((item) => `${item.categoryId}:${item.experienceLevel}`).join(',')}`;
}

function RecommendationsList({ user }: { user: CurrentUser }) {
  const router = useRouter();
  const state = useLoad(interestsKey(user), getRecommendations);

  return (
    <Section title="Recommended for you">
      {!state.value ? (
        <Loading label="Loading recommendations…" />
      ) : state.value.kind === 'error' ? (
        <Body muted>Recommendations could not be loaded right now.</Body>
      ) : state.value.data.items.length === 0 ? (
        user.interests.length === 0 ? (
          <>
            <Body muted>Add interests on your profile to get personalised recommendations.</Body>
            <Button variant="outline" label="Add interests" onPress={() => router.push('/profile')} />
          </>
        ) : (
          <Body muted>No recommended activities right now.</Body>
        )
      ) : (
        <>
          <Body muted>{BASIS_LABEL[state.value.data.basis]}</Body>
          {state.value.data.items.map((listing) => (
            <ListingCard key={listing.id} listing={listing} />
          ))}
        </>
      )}
    </Section>
  );
}

/**
 * Kişiselleştirilmiş öneriler (US-26; FR-39, FR-40, UC-16). Yalnızca oturum açmış kullanıcılara
 * gösterilir; servis hatasında keşif listesini engellemez (NFR-11).
 */
export function RecommendationsSection() {
  const { user } = useAuth();
  if (!user) return null;
  return <RecommendationsList user={user} />;
}

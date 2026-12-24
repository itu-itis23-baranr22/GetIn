import { Body, Heading, Screen, Section } from '../components/ui';

export default function PrivacyNotice() {
  return (
    <Screen>
      <Heading>Privacy notice</Heading>
      <Section title="What we collect">
        <Body>GetIn uses your name and email address. Your password is stored only in hashed form.</Body>
        <Body>You choose which profile details to add, including a photo link, bio, interests and experience levels. We do not store your date of birth.</Body>
        <Body>If you verify your student status, we use your university email address for that check.</Body>
      </Section>
      <Section title="Location">
        <Body>GetIn uses your device location when you allow it for a location feature. Your public profile does not show your email address or location.</Body>
      </Section>
      <Section title="AI features">
        <Body>Text such as listing descriptions, messages, bios and interests can be sent to external AI services. GetIn does not send stored account identifiers, device coordinates or exact meeting points to those services.</Body>
      </Section>
      <Section title="Moderation">
        <Body>Moderators can read the messages of an activity board while they review a report or flagged content from that board.</Body>
      </Section>
      <Section title="Your rights">
        <Body>You can edit your profile or delete your account. Account deletion removes your personal data under the right to erasure.</Body>
      </Section>
    </Screen>
  );
}

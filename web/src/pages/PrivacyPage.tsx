const SECTIONS: { title: string; items: string[] }[] = [
  {
    title: 'What we collect',
    items: [
      'Only the personal data GetIn needs to work: your name, email address, a password (stored only in hashed form), and the profile details you choose to add (photo link, bio, interests and experience levels).',
      'We do not store your date of birth. When you sign up you only confirm that you are at least 18 years old.',
      'If you verify your student status, the university email address you give is used for that check.',
    ],
  },
  {
    title: 'Location',
    items: [
      'Your device location is used only after you allow it, when you first use a location function such as the map around you.',
      'Other members never see your email address or your location on your public profile.',
    ],
  },
  {
    title: 'AI features',
    items: [
      'Only the text being processed (for example a listing description, a message, a bio or your interests) is sent to external AI services.',
      'Stored account data such as names and email addresses, device coordinates and exact meeting points are not sent.',
    ],
  },
  {
    title: 'Moderation',
    items: [
      'Moderators can read the messages of an activity board while they review a report or flagged content from that board.',
    ],
  },
  {
    title: 'Your rights',
    items: [
      'You can edit your profile at any time.',
      'You can delete your account. Your personal data is then removed, in line with the right to erasure under KVKK and GDPR.',
    ],
  },
]

/** Kayıt ekranındaki "privacy notice" bağlantısının açtığı sayfa. İçerik, gereksinim belgesindeki gizlilik maddelerinin özetidir. */
export default function PrivacyPage() {
  return (
    <section className="mx-auto grid w-full max-w-2xl gap-8 py-12 md:py-20">
      <div className="grid gap-2">
        <h1 className="font-display text-4xl font-bold tracking-tight">Privacy notice</h1>
        <p className="text-muted-foreground">
          How GetIn handles your personal data. We follow the principles of KVKK and GDPR: collect as
          little as possible and keep you in control.
        </p>
      </div>
      {SECTIONS.map((section) => (
        <div key={section.title} className="grid gap-3">
          <h2 className="font-display text-2xl font-bold tracking-tight">{section.title}</h2>
          <ul className="grid list-disc gap-2 pl-5 text-sm">
            {section.items.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </div>
      ))}
    </section>
  )
}

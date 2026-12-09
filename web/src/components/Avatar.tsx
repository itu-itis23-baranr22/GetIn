import { useState } from 'react'
import { initials } from '@/lib/profile'

/** Profil fotoğrafı; yoksa ya da yüklenemezse adın baş harfleri. */
export default function Avatar({ name, photoUrl }: { name: string; photoUrl: string | null }) {
  const [failedUrl, setFailedUrl] = useState<string | null>(null)

  if (photoUrl && failedUrl !== photoUrl) {
    return (
      <img
        src={photoUrl}
        alt={`Photo of ${name}`}
        onError={() => setFailedUrl(photoUrl)}
        className="size-20 shrink-0 rounded-full border object-cover"
      />
    )
  }
  return (
    <div
      aria-hidden
      className="grid size-20 shrink-0 place-items-center rounded-full bg-gradient-to-br from-primary to-secondary font-display text-2xl font-bold text-primary-foreground"
    >
      {initials(name)}
    </div>
  )
}

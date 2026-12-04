import type { ExperienceLevel } from '@/lib/auth-api'

export const LEVEL_LABEL: Record<ExperienceLevel, string> = {
  beginner: 'Beginner',
  intermediate: 'Intermediate',
  advanced: 'Advanced',
}

export const EXPERIENCE_LEVELS: ExperienceLevel[] = ['beginner', 'intermediate', 'advanced']

/** Puan henüz yoksa (null) ya da kullanıcı yeni üyeyse "New member"; aksi hâlde tek ondalıkla "4.8 / 5". */
export function trustLabel(trust: { score: number | null; isNewMember: boolean }): string {
  if (trust.isNewMember || trust.score === null) return 'New member'
  return `${Math.round(trust.score * 10) / 10} / 5`
}

export function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]!.toUpperCase())
    .join('')
}

export function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString('en-GB', {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  })
}

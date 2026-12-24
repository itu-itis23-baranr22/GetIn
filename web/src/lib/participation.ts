import type { JoinRequest, JoinRequestStatus } from '@/lib/participation-api'

/** İstek gönderildikten sonra kullanıcıya ne olduğunu söyler (US-18-S1, US-20-S1, US-36-S2/S3/S4). */
export function joinResultMessage(request: JoinRequest): string {
  switch (request.status) {
    case 'approved':
      return "You're in! The exact meeting point is now shown below."
    case 'waitlisted':
      return request.waitlistPosition
        ? `The activity is full. You are #${request.waitlistPosition} on the waitlist.`
        : 'The activity is full. You are on the waitlist.'
    default:
      return 'Request sent. The organizer will approve or decline it.'
  }
}

/** "İsteklerim" listesinde ve organizatör panelinde durum etiketleri. */
export const STATUS_LABEL: Record<JoinRequestStatus, string> = {
  pending: 'Waiting for approval',
  approved: 'Going',
  waitlisted: 'On the waitlist',
  offered: 'Place offered',
  rejected: 'Declined',
  expired: 'Expired',
  withdrawn: 'Withdrawn',
  removed: 'Removed by the organizer',
}

/** Katılım isteğinin durum etiketi; otomatik moderasyon çıkarmasını organizatörden ayırır. */
export function requestStatusLabel(
  request: Pick<JoinRequest, 'status' | 'removalReason'>,
): string {
  if (request.status === 'removed' && request.removalReason) {
    return 'Removed for flagged messages'
  }
  return STATUS_LABEL[request.status]
}

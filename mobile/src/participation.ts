import type { JoinRequest, JoinRequestStatus } from './api/types';

/** İstek gönderildikten sonra kullanıcıya ne olduğunu söyler (US-18, US-20, US-36). */
export function joinResultMessage(request: JoinRequest): string {
  switch (request.status) {
    case 'approved':
      return "You're in! The exact meeting point is now shown.";
    case 'waitlisted':
      return request.waitlistPosition
        ? `The activity is full. You are #${request.waitlistPosition} on the waitlist.`
        : 'The activity is full. You are on the waitlist.';
    default:
      return 'Request sent. The organizer will approve or decline it.';
  }
}

export const STATUS_LABEL: Record<JoinRequestStatus, string> = {
  pending: 'Waiting for approval',
  approved: 'Going',
  waitlisted: 'On the waitlist',
  offered: 'Place offered',
  rejected: 'Declined',
  expired: 'Expired',
  withdrawn: 'Withdrawn',
  removed: 'Removed by the organizer',
};

/** Kullanıcının hâlâ ilgilendiği istekler. */
export const ACTIVE_STATUSES: JoinRequestStatus[] = ['pending', 'approved', 'waitlisted', 'offered'];

import type { NotificationGroup, NotificationPage } from './api/types';

/** Bildirim türlerinin sekmeleri (#165); backend'deki NOTIFICATION_GROUPS ile aynı. */
const TYPES: Record<Exclude<NotificationGroup, 'account'>, string[]> = {
  requests: [
    'join_request_received', 'join_request_approved', 'join_request_rejected', 'join_request_expired',
    'join_request_waitlisted', 'waitlist_offer', 'waitlist_offer_expired', 'membership_request_received',
  ],
  activities: [
    'listing_changed', 'listing_cancelled', 'listing_removed', 'participant_left', 'participant_removed',
    'activity_reminder', 'participants_needed',
  ],
  messages: ['new_message'],
  ratings: ['rating_window_opened', 'marked_no_show', 'dispute_decided'],
};

function groupOf(type: string): NotificationGroup {
  const found = (Object.keys(TYPES) as (keyof typeof TYPES)[]).find((group) => TYPES[group].includes(type));
  return found ?? 'account';
}

type ServerPage = Omit<NotificationPage, 'unreadByGroup'> & Partial<Pick<NotificationPage, 'unreadByGroup'>>;

/**
 * Sekmeleri bilmeyen sunucu `group` filtresini yok sayar ve sayaçları göndermez; o zaman sekme ve
 * sayaçlar gelen sayfadan (son 50 bildirim) hesaplanır.
 */
export function withGroups(page: ServerPage, group?: NotificationGroup): NotificationPage {
  if (page.unreadByGroup) return { ...page, unreadByGroup: page.unreadByGroup };
  const unreadByGroup = { requests: 0, activities: 0, messages: 0, ratings: 0, account: 0 };
  for (const item of page.items) if (!item.readAt) unreadByGroup[groupOf(item.type)] += 1;
  const items = group ? page.items.filter((item) => groupOf(item.type) === group) : page.items;
  return { ...page, items, unreadByGroup };
}

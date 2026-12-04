import { createClubPendingResponse } from '../fixtures/clubs';
import { hikingCategory } from '../fixtures/categories';
import { listingDetailResponses } from '../fixtures/listings';
import { joinRequestResponses } from '../fixtures/participation';

it('shows the same listing without exposing the exact location to a visitor', () => {
  const approved = listingDetailResponses.asApprovedParticipant;
  const visitor = listingDetailResponses.asVisitor;

  expect(approved.status).toBe(200);
  expect(visitor.status).toBe(200);
  expect(visitor.body.id).toBe(approved.body.id);
  expect(visitor.body.category.id).toBe(hikingCategory.id);
  expect(visitor.body.publicArea).toEqual(approved.body.publicArea);
  expect(visitor.body.exactLocation).toBeNull();
  expect(approved.body.exactLocation.address).toEqual(expect.any(String));
  expect(approved.body.viewer.joinRequestId).toBe(joinRequestResponses.pending.body.id);
});

it('distinguishes pending participation from joining a full listing', () => {
  const { pending, waitlisted } = joinRequestResponses;

  expect(pending.status).toBe(201);
  expect(waitlisted.status).toBe(201);
  expect(pending.body.listing.id).toBe(listingDetailResponses.asVisitor.body.id);
  expect(pending.body).toMatchObject({ status: 'pending', waitlistPosition: null, offer: null });
  expect(waitlisted.body).toMatchObject({
    status: 'waitlisted', waitlistPosition: 2, offer: null, listing: { status: 'full' },
  });
});

it('shows a newly created club awaiting approval before the requester becomes an admin', () => {
  expect(createClubPendingResponse).toMatchObject({
    status: 201,
    body: {
      status: 'pending',
      memberCount: 0,
      viewer: { role: 'none', membershipRequestStatus: null },
    },
  });
});

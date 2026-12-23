# GetIn — Requirements Specification v1.2, Appendix A
# Task T-09: acceptance criteria of the user stories below.

Feature: T-09 Participation management & notifications

  # US-18 — Request to join an activity
  # As a participant,
  # I want to send a join request, optionally with a message,
  # so that I can take part.
  @US-18 @FR-22.1 @FR-27.1 @must
  Scenario: US-18-S1 Send a join request
    Given an open activity with free places whose join mode is "approval required"
    When I send a join request with the message "first longer hike for me"
    Then my request is stored with status "pending"
    And the organizer is notified and sees my message

  @US-18 @FR-22.1 @must
  Scenario: US-18-S2 Duplicate request
    Given I already have a pending, approved or waitlisted request for an activity
    When I send another join request to the same activity
    Then the request is refused and the status of my existing request is shown

  @US-18 @FR-22.2 @must
  Scenario: US-18-S3 Own or started activity
    Given I am the organizer of an activity, or the activity has already started
    When I try to send a join request to it
    Then the request is refused

  @US-18 @FR-24.1 @must
  Scenario: US-18-S4 Two requests for the last place at the same time
    Given an activity whose join mode is "open" has exactly 1 free place
    When two participants send a join request at the same moment
    Then exactly one of them is approved
    And the other is placed first on the waitlist
    And the number of approved participants never exceeds the capacity

  @US-18 @FR-24.1 @must
  Scenario: US-18-S5 Many requests for the last places
    Given an activity whose join mode is "open" has 2 free places
    When 20 participants send a join request within one second
    Then exactly 2 are approved and 18 are waitlisted in the order their requests were received

  @US-18 @FR-22.3 @must
  Scenario: US-18-S6 No new request after a rejection
    Given the organizer rejected my request for an activity
    When I send a new join request to the same activity
    Then the request is refused

  @US-18 @FR-22.4 @must
  Scenario: US-18-S7 Pending requests expire
    Given my request for an activity whose join mode is "approval required" is still pending
    When the activity starts
    Then my request expires and I am notified

  # US-19 — Approve or reject join requests
  # As an organizer,
  # I want to approve or reject join requests
  # so that I decide who takes part.
  @US-19 @FR-23.1 @FR-27.1 @must
  Scenario: US-19-S1 Approve a request
    Given my activity has a capacity of 6, I am its organizer and it has 3 approved participants
    When I approve a pending request
    Then the user becomes an approved participant
    And 1 free place is left
    And the user is notified

  @US-19 @FR-23.1 @must
  Scenario: US-19-S2 Reject a request
    Given my activity has a pending request
    When I reject the request
    Then the request status becomes "rejected"
    And the user is notified

  @US-19 @FR-24.1 @must
  Scenario: US-19-S3 No free places
    Given my activity is full
    When I try to approve a pending request
    Then the approval is refused
    And I am offered to move the user to the waitlist

  @US-19 @FR-24.3 @FR-27.1 @must
  Scenario: US-19-S4 Pending requests when the activity becomes full
    Given my activity has 1 free place and 3 pending requests
    When I approve one of them
    Then the other 2 requests are moved to the waitlist in the order they were received
    And their senders are notified

  @US-19 @FR-23.5 @must
  Scenario: US-19-S5 Remove a participant
    Given my activity starts in 5 hours and has an approved participant
    When I remove the participant
    Then the participant is notified
    And no last-minute cancellation is recorded for them
    And the place is offered to the first person on the waitlist, if any

  # US-20 — Waitlist with confirmed promotion
  # As a person on a waitlist,
  # I want to be offered a free place and confirm it
  # so that I only join when I can really come.
  @US-20 @FR-24.2 @must
  Scenario: US-20-S1 Join a full activity
    Given an activity is at full capacity
    When I send a join request
    Then I am added to the waitlist
    And I see my position on the waitlist

  @US-20 @FR-25.1 @FR-25.2 @FR-27.1 @must
  Scenario: US-20-S2 Offer and confirmation
    Given I am first on the waitlist of an activity that starts in 3 days
    When an approved participant leaves the activity
    Then I receive an offer for the place with a deadline of 2 hours
    And I become an approved participant only after I select "I'm joining"

  @US-20 @FR-25.3 @must
  Scenario: US-20-S3 No answer
    Given I received an offer for a place
    When I do not answer before the deadline
    Then the offer passes to the next person on the waitlist
    And I am removed from the waitlist without any penalty

  @US-20 @FR-25.3 @must
  Scenario: US-20-S4 Decline the offer
    Given I received an offer for a place
    When I select "I can't come"
    Then the offer passes to the next person on the waitlist
    And no cancellation is recorded for me

  @US-20 @FR-25.2 @must
  Scenario: US-20-S5 Short deadline close to the start
    Given an activity starts in 2 hours
    When a place becomes free and I am first on the waitlist
    Then the deadline of my offer is 30 minutes

  @US-20 @FR-25.1 @must
  Scenario: US-20-S6 Waitlist order
    Given three users are on the waitlist
    When two places become free
    Then the offers go to the two users who joined the waitlist first, in order

  @US-20 @FR-25.1 @must
  Scenario: US-20-S7 The offered place is reserved
    Given a place of an "open" activity has been offered to me and I have not answered yet
    When another participant sends a join request to the activity
    Then that request is placed on the waitlist
    And the place stays reserved for me until I answer or the deadline passes

  @US-20 @FR-25.2 @must
  Scenario: US-20-S8 Offer never ends after the start
    Given an activity starts in 20 minutes
    When a place becomes free and I am first on the waitlist
    Then my offer ends at the start time of the activity

  @US-20 @FR-24.1 @must
  Scenario: US-20-S9 Confirmation and new requests at the same time
    Given the last place is offered to me
    When I confirm the offer while another participant sends a join request
    Then I am approved and the other request is waitlisted
    And the organizer and approved participants never exceed the capacity

  # US-21 — Leave an activity
  # As a participant,
  # I want to leave an activity or withdraw my request
  # so that my place is freed.
  @US-21 @FR-26.1 @FR-27.1 @must
  Scenario: US-21-S1 Leave an activity
    Given I am an approved participant of an upcoming activity
    When I leave the activity
    Then I am removed from the participant list
    And the organizer is notified
    And the place is offered to the first person on the waitlist, if any

  @US-21 @FR-26.2 @NFR-09.2 @must
  Scenario: US-21-S2 Late cancellation warning
    Given the activity starts in less than 24 hours
    When I choose to leave it
    Then I am warned that a last-minute cancellation lowers my trust score
    And I must confirm before I am removed

  @US-21 @FR-26.3 @must
  Scenario: US-21-S3 No penalty after a last-minute promotion
    Given I was promoted from the waitlist less than 24 hours before the activity starts
    When I leave the activity before it starts
    Then no last-minute cancellation is recorded for me

  @US-21 @FR-26.2 @must
  Scenario: US-21-S4 Penalty for a normal late cancellation
    Given I was approved 5 days before the activity
    When I leave it 3 hours before the start
    Then a last-minute cancellation is recorded for me

  @US-21 @FR-26.3 @must
  Scenario: US-21-S5 No penalty after a change of plan
    Given the organizer moved the activity to another day after I was approved
    When I leave the activity less than 24 hours before the new start
    Then no last-minute cancellation is recorded for me

  @US-21 @FR-26.1 @must
  Scenario: US-21-S6 Withdraw a pending request
    Given I have a pending join request for an activity
    When I withdraw the request
    Then the request is deleted
    And no last-minute cancellation is recorded for me

  # US-22 — Receive notifications and reminders
  # As a user,
  # I want to be notified about events of my activities
  # so that I do not miss anything.
  @US-22 @FR-27.1 @must
  Scenario: US-22-S1 In-app notification
    Given my join request is approved
    When I open the notification list on web or mobile
    Then I see an unread notification about the approval

  @US-22 @FR-28.1 @must
  Scenario: US-22-S2 Push notification on mobile
    Given I have allowed push notifications in the mobile app
    When my join request is approved
    Then I receive a push notification on my phone

  @US-22 @FR-27.2 @FR-29 @must
  Scenario: US-22-S3 Activity reminders
    Given I am an approved participant of an activity
    When the activity starts in 24 hours, and again when it starts in 2 hours
    Then I receive a reminder notification each time

  @US-22 @NFR-11 @must
  Scenario: US-22-S4 Push delivery fails
    Given the push notification service is unavailable
    When an approval notification is sent
    Then the in-app notification is still created
    And push delivery is retried

  @US-22 @FR-27.1 @must
  Scenario: US-22-S5 Offer expired
    Given I did not answer an offer for a place before the deadline
    When the deadline passes
    Then I receive a notification that the offer has expired

  @US-22 @FR-27.4 @should
  Scenario: US-22-S6 Filter notifications by group
    Given I have unread notifications across several types
    When I open the notifications view and select one of the five groups (Requests, Activities, Messages, Ratings, Account & moderation)
    Then I see only notifications in that group across pages
    And each group shows its matching unread count

  # US-38 — Choose push notifications
  # As a mobile user,
  # I want to turn push notifications off per event type
  # so that my phone alerts me only about what matters to me.
  @US-38 @FR-27.2 @FR-28.2 @must
  Scenario: US-38-S1 Turn off a type
    Given I have turned off push notifications for new messages
    When a new message is posted on my activity's board
    Then I receive no push notification
    And the in-app notification is still created

  @US-38 @FR-28.2 @must
  Scenario: US-38-S2 Other types unaffected
    Given I have turned off push notifications for new messages only
    When my join request is approved
    Then I receive a push notification

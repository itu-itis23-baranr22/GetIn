# GetIn — Requirements Specification v1.2, Appendix A
# Task T-06: acceptance criteria of the user stories below.

Feature: T-06 Activity listing management

  # US-09 — Create an activity listing
  # As an organizer,
  # I want to create a listing
  # so that others can find and join my activity.
  @US-09 @FR-10.1 @must
  Scenario: US-09-S1 Publish a valid listing
    Given I am signed in
    When I fill in all required fields, pick a location on the map and publish
    Then the listing is saved with status "open"
    And it appears in discovery results

  @US-09 @FR-10.3 @must
  Scenario: US-09-S2 Date in the past
    Given I am creating a listing
    When I choose a start time in the past
    Then the listing is not published
    And I see the error "The start time must be in the future"

  @US-09 @FR-10.4 @must
  Scenario: US-09-S3 Invalid capacity
    Given I am creating a listing
    When I enter a capacity lower than 2
    Then the listing is not published
    And I see a validation message for the capacity field

  @US-09 @FR-10.2 @must
  Scenario: US-09-S4 Missing required field
    Given I am creating a listing
    When I publish it without a title
    Then the listing is not published
    And the title field is marked as required

  @US-09 @FR-59.1 @must
  Scenario: US-09-S5 Optional minimum number of participants
    Given I am creating a listing with capacity 10
    When I set the minimum number of participants to 6 and publish
    Then the listing is saved with minimum 6 and displays progress towards 6 needed
    And a minimum below 2 or above 10 is rejected with a validation message

  # US-10 — Edit my listing
  # As an organizer,
  # I want to edit my listing
  # so that participants always see correct information.
  @US-10 @FR-11.1 @FR-11.2 @FR-27.2 @must
  Scenario: US-10-S1 Change time or location
    Given I am the organizer of an open activity with approved participants
    When I change its start time or location
    Then the listing is updated
    And the approved participants are notified of the change

  @US-10 @FR-11.3 @must
  Scenario: US-10-S2 Capacity below participant count
    Given my activity has 5 approved participants
    When I set the capacity to 4
    Then the change is rejected with a message that the capacity cannot be lower than the number of approved participants

  @US-10 @FR-59.1 @must
  Scenario: US-10-S3 Lower minimum participants before the 3-hour cutoff
    Given my activity starts in 12 hours with minimum 8 and capacity 10
    When I lower the minimum number of participants to 5
    Then the updated minimum is saved

  @US-10 @FR-59.2 @must
  Scenario: US-10-S4 Minimum participants edit limits
    Given my activity has at least one approved participant, or starts in less than 3 hours
    When I try to raise the minimum number of participants, or change it within 3 hours of the start
    Then the change is rejected with a validation message

  # US-11 — Cancel my listing
  # As an organizer,
  # I want to cancel my activity
  # so that participants know it will not take place.
  @US-11 @FR-12.1 @FR-12.2 @FR-27.2 @must
  Scenario: US-11-S1 Cancel an activity
    Given I am the organizer of an upcoming activity
    When I cancel it
    Then its status becomes "cancelled"
    And it no longer appears in discovery results
    And all approved and waitlisted participants are notified

  @US-11 @FR-12.1 @must
  Scenario: US-11-S2 Past activity
    Given an activity has already ended
    When I try to cancel it
    Then the cancellation is rejected

  @US-11 @NFR-09.2 @must
  Scenario: US-11-S3 Confirmation before cancelling
    Given I am the organizer of an upcoming activity
    When I select "Cancel listing"
    Then I am asked to confirm
    And the activity is cancelled only after I confirm

  @US-11 @FR-59.3 @FR-27.2 @must
  Scenario: US-11-S4 Automatic cancellation when minimum is not reached
    Given an upcoming activity has minimum 6, 4 approved participants (5 including the organizer) and 2 pending requests
    When 3 hours remain before the start
    Then the system cancels the activity automatically with the reason "Not enough participants"
    And pending requests, waitlist entries and offers end
    And the organizer, approved participants, pending requesters and waitlisted users are notified

  @US-11 @FR-59.3 @must
  Scenario: US-11-S5 Activity continues when minimum is reached
    Given an upcoming activity has minimum 6 and 5 approved participants (6 including the organizer)
    When 3 hours remain before the start
    Then the activity stays active and is not cancelled

  @US-11 @FR-59.4 @FR-27.2 @must
  Scenario: US-11-S6 Early warning 24 hours before start
    Given an activity created 3 days before its start has minimum 6 and 3 participants including the organizer
    When 24 hours remain before the start
    Then the organizer receives a notification that 3 more participants are needed
    And no early warning is sent for a listing created less than 24 hours before its start

  # US-12 — View listing details without revealing the meeting point
  # As a participant,
  # I want the exact meeting point to stay private until people are approved
  # so that nobody can find a group without joining.
  @US-12 @FR-13.1 @must
  Scenario: US-12-S1 Details before approval
    Given I am not an approved participant of an activity
    When I open its listing
    Then I see the category, date and time, district, capacity, free places, difficulty, requirements and cost
    And the exact meeting point is not shown

  @US-12 @FR-13.1 @must
  Scenario: US-12-S2 Details after approval
    Given I am an approved participant of an activity
    When I open its listing
    Then I also see the exact meeting point

  @US-12 @FR-13.2 @must
  Scenario: US-12-S3 Map shows an area, not a point
    Given I am not an approved participant of an activity
    When I look at the activity on the map
    Then I see a shaded area of the district instead of a marker at the meeting point

  @US-12 @FR-13.2 @must
  Scenario: US-12-S4 Distances do not reveal the point
    Given I am not an approved participant of an activity
    When I search for it from several different locations
    Then every distance is measured to the centre of its district, not to the meeting point
    And no response of the system contains the exact coordinates

  @US-12 @FR-13.3 @must
  Scenario: US-12-S5 Access ends when I leave
    Given I was an approved participant and saw the exact meeting point
    When I leave the activity or the organizer removes me
    Then the exact meeting point is no longer shown to me

  # US-36 — Choose the join mode of a listing
  # As an organizer,
  # I want to choose whether requests need my approval
  # so that open events need no work from me.
  @US-36 @FR-10.1 @must
  Scenario: US-36-S1 Join mode is chosen when creating a listing
    Given I am creating a listing
    When I publish it
    Then I must have chosen the join mode "approval required" or "open"

  @US-36 @FR-23.2 @must
  Scenario: US-36-S2 Open listing
    Given my listing's join mode is "open" and it has free places
    When a participant sends a join request
    Then the request is approved immediately and the participant is notified

  @US-36 @FR-24.2 @must
  Scenario: US-36-S3 Open listing when full
    Given my listing's join mode is "open" and it is full
    When a participant sends a join request
    Then the request is placed on the waitlist

  @US-36 @FR-23.1 @must
  Scenario: US-36-S4 Approval-required listing
    Given my listing's join mode is "approval required"
    When a participant sends a join request
    Then the request stays pending until I approve or reject it

  @US-36 @FR-23.3 @FR-23.4 @must
  Scenario: US-36-S5 Switch to open
    Given my listing has 3 pending requests and 2 free places
    When I change the join mode to "open"
    Then the first 2 requests are approved and the third is waitlisted

  # US-43 — Limits against spam
  # As an organizer,
  # I want limits on requests and listings per user
  # so that spammers cannot flood the platform.
  @US-43 @FR-55.1 @should
  Scenario: US-43-S1 Too many pending requests
    Given I already have 10 pending join requests
    When I send another join request
    Then the request is refused with a message that I must wait for answers first

  @US-43 @FR-55.3 @should
  Scenario: US-43-S2 Too many listings in one day
    Given I have published 5 listings today
    When I try to publish another listing
    Then publishing is refused until the next day

  @US-43 @FR-55.1 @should
  Scenario: US-43-S3 Waitlisted requests are not counted
    Given I have 10 waitlisted requests and no pending requests
    When I send a join request to another activity
    Then the request is accepted for processing

  @US-43 @FR-55.2 @should
  Scenario: US-43-S4 Daily request limit
    Given I have sent 30 join requests today
    When I send another join request
    Then it is refused until the next day

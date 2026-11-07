# GetIn — Requirements Specification v1.0, Appendix A
# Task T-06: acceptance criteria of the user stories below.

Feature: T-06 Activity listing management

  # US-09 — Create an activity listing (WBS-6.1, WBS-6.2, WBS-6.3; FR-10; UC-04; Must)
  # As an organizer,
  # I want to create a listing with category, date and time, location, capacity, difficulty, requirements and cost
  # so that others can find my activity and join it.
  @US-09 @FR-10 @must
  Scenario: US-09-S1 Publish a valid listing
    Given I am signed in
    When I fill in all required fields, pick a location on the map and publish
    Then the listing is saved with status "open"
    And it appears in discovery results

  @US-09 @FR-10 @must
  Scenario: US-09-S2 Date in the past
    Given I am creating a listing
    When I choose a start time in the past
    Then the listing is not published
    And I see the error "The start time must be in the future"

  @US-09 @FR-10 @must
  Scenario: US-09-S3 Invalid capacity
    Given I am creating a listing
    When I enter a capacity lower than 2
    Then the listing is not published
    And I see a validation message for the capacity field

  # US-10 — Edit my listing (WBS-6.1, WBS-6.2, WBS-6.3; FR-11; UC-06; Must)
  # As an organizer,
  # I want to edit my listing
  # so that participants always see correct information.
  @US-10 @FR-11 @must
  Scenario: US-10-S1 Change time or location
    Given I am the organizer of an open activity with approved participants
    When I change its start time or location
    Then the listing is updated
    And the approved participants are notified of the change

  @US-10 @FR-11 @must
  Scenario: US-10-S2 Capacity below participant count
    Given my activity has 5 approved participants
    When I set the capacity to 4
    Then the change is rejected with a message that the capacity cannot be lower than the number of approved participants

  # US-11 — Cancel my listing (WBS-6.1, WBS-6.2, WBS-6.3; FR-12; UC-06; Must)
  # As an organizer,
  # I want to cancel my activity
  # so that participants know it will not take place.
  @US-11 @FR-12 @must
  Scenario: US-11-S1 Cancel an activity
    Given I am the organizer of an upcoming activity
    When I cancel it
    Then its status becomes "cancelled"
    And it no longer appears in discovery results
    And all approved and waitlisted participants are notified

  @US-11 @FR-12 @must
  Scenario: US-11-S2 Past activity
    Given an activity has already ended
    When I try to cancel it
    Then the cancellation is rejected

  # US-12 — View listing details without revealing the meeting point (WBS-6.1, WBS-6.2, WBS-6.3, WBS-8.1; FR-13; UC-08; Must)
  # As a participant,
  # I want to see the details of a listing while the exact meeting point stays private until I am approved
  # so that I can decide whether to join and nobody can find a group of people without joining.
  @US-12 @FR-13 @must
  Scenario: US-12-S1 Details before approval
    Given I am not an approved participant of an activity
    When I open its listing
    Then I see the category, date and time, district, capacity, free places, difficulty, requirements and cost
    And the exact meeting point is not shown

  @US-12 @FR-13 @must
  Scenario: US-12-S2 Details after approval
    Given I am an approved participant of an activity
    When I open its listing
    Then I also see the exact meeting point

  @US-12 @FR-13 @must
  Scenario: US-12-S3 Map shows an area, not a point
    Given I am not an approved participant of an activity
    When I look at the activity on the map
    Then I see a shaded area of the district instead of a marker at the meeting point

  @US-12 @FR-13 @must
  Scenario: US-12-S4 Distances do not reveal the point
    Given I am not an approved participant of an activity
    When I search for it from several different locations
    Then every distance is measured to the centre of its district, not to the meeting point
    And no response of the system contains the exact coordinates

  @US-12 @FR-13 @must
  Scenario: US-12-S5 Access ends when I leave
    Given I was an approved participant and saw the exact meeting point
    When I leave the activity or the organizer removes me
    Then the exact meeting point is no longer shown to me

  # US-36 — Choose the join mode of a listing (WBS-6.1, WBS-9.1, WBS-9.3; FR-10, FR-23; UC-04, UC-10; Must)
  # As an organizer,
  # I want to choose whether join requests need my approval or are approved automatically
  # so that small open events need no work from me while I can still choose participants for others.
  @US-36 @FR-10 @FR-23 @must
  Scenario: US-36-S1 Join mode is chosen when creating a listing
    Given I am creating a listing
    When I publish it
    Then I must have chosen the join mode "approval required" or "open"

  @US-36 @FR-10 @FR-23 @must
  Scenario: US-36-S2 Open listing
    Given my listing's join mode is "open" and it has free places
    When a participant sends a join request
    Then the request is approved immediately and the participant is notified

  @US-36 @FR-10 @FR-23 @must
  Scenario: US-36-S3 Open listing when full
    Given my listing's join mode is "open" and it is full
    When a participant sends a join request
    Then the request is placed on the waitlist

  @US-36 @FR-10 @FR-23 @must
  Scenario: US-36-S4 Approval-required listing
    Given my listing's join mode is "approval required"
    When a participant sends a join request
    Then the request stays pending until I approve or reject it

  @US-36 @FR-10 @FR-23 @must
  Scenario: US-36-S5 Switch to open
    Given my listing has 3 pending requests and 2 free places
    When I change the join mode to "open"
    Then the first 2 requests are approved and the third is waitlisted

  # US-43 — Limits against spam (WBS-6.1, WBS-9.1; FR-55; UC-04, UC-09; Should)
  # As a participant and organizer,
  # I want the number of join requests and listings per user to be limited
  # so that spammers cannot flood organizers or the discovery page.
  @US-43 @FR-55 @should
  Scenario: US-43-S1 Too many pending requests
    Given I already have 10 pending join requests
    When I send another join request
    Then the request is refused with a message that I must wait for answers first

  @US-43 @FR-55 @should
  Scenario: US-43-S2 Too many listings in one day
    Given I have published 5 listings today
    When I try to publish another listing
    Then publishing is refused until the next day

  @US-43 @FR-55 @should
  Scenario: US-43-S3 Waitlisted requests are not counted
    Given I have 10 waitlisted requests and no pending requests
    When I send a join request to another activity
    Then the request is accepted for processing

  @US-43 @FR-55 @should
  Scenario: US-43-S4 Daily request limit
    Given I have sent 30 join requests today
    When I send another join request
    Then it is refused until the next day

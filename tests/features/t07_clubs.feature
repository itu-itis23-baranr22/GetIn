# GetIn — Requirements Specification v1.1, Appendix A
# Task T-07: acceptance criteria of the user stories below.

Feature: T-07 Organization & club management

  # US-13 — Request a club account
  # As a verified student,
  # I want to request a club account
  # so that my club can publish official events.
  @US-13 @FR-14.1 @must
  Scenario: US-13-S1 Request a club
    Given I am a verified student
    When I request a club account with a name, university and description
    Then the request is sent to the moderators
    And the club is not visible until it is approved

  @US-13 @FR-14.2 @must
  Scenario: US-13-S2 Club approved
    Given my club request is pending
    When a moderator approves it
    Then the club page becomes visible
    And I become its first club administrator

  @US-13 @FR-14.1 @must
  Scenario: US-13-S3 Not verified
    Given I am not a verified student
    When I try to request a club account
    Then the request is refused with a message that verification is required

  # US-14 — Manage club members
  # As a club administrator,
  # I want to manage members and administrators
  # so that the club shows the right people.
  @US-14 @FR-15.1 @must
  Scenario: US-14-S1 Accept a membership request
    Given a student has requested membership of my club
    When I accept the request
    Then the student appears on the club's member list

  @US-14 @FR-15.3 @must
  Scenario: US-14-S2 Appoint an administrator
    Given a user is a member of my club
    When I give them the club administrator role
    Then they can publish official events for the club

  @US-14 @FR-15.2 @must
  Scenario: US-14-S3 Remove a member
    Given a user is a member of my club
    When I remove them
    Then they can no longer join members-only events of the club

  @US-14 @FR-15.4 @must
  Scenario: US-14-S4 Regular member
    Given I am a member but not an administrator of a club
    When I try to change the member list
    Then the request is refused

  @US-14 @FR-15.5 @must
  Scenario: US-14-S5 Last administrator
    Given I am the only administrator of my club
    When I try to give up the administrator role or another user tries to remove me
    Then the change is refused with a message that a club needs at least one administrator

  # US-15 — Publish an official club event
  # As a club administrator,
  # I want to publish official club events
  # so that students see that the club organises them.
  @US-15 @FR-16.1 @must
  Scenario: US-15-S1 Official event badge
    Given I am an administrator of an active club
    When I publish a listing on behalf of the club
    Then the listing shows the club's name and badge

  @US-15 @FR-16.2 @must
  Scenario: US-15-S2 Members-only event
    Given my club has published an event restricted to club members
    When a user who is not a member sends a join request
    Then the request is refused with a message that the event is for club members

  @US-15 @FR-17.1 @must
  Scenario: US-15-S3 Event on the club page
    Given my club has published an official event
    When any user opens the club page
    Then the event appears in the club's upcoming events

  # US-33 — Approve club requests
  # As a moderator,
  # I want to approve or reject club requests
  # so that only real clubs publish official events.
  @US-33 @FR-27.3 @FR-51 @must
  Scenario: US-33-S1 Approve a club
    Given a club request is in the moderation queue
    When I approve it
    Then the club becomes active and the requester is notified

  @US-33 @FR-51 @must
  Scenario: US-33-S2 Reject a club
    Given a club request is in the moderation queue
    When I reject it with a reason
    Then no club is created and the requester is notified with the reason

  # US-34 — Visit a club page and request membership
  # As a student,
  # I want to see a club's page and request membership
  # so that I can join the club.
  @US-34 @FR-17.1 @FR-17.3 @must
  Scenario: US-34-S1 Club page
    Given an active club with members and upcoming official events
    When I open the club page
    Then I see its description, number of members and upcoming official events

  @US-34 @FR-17.2 @must
  Scenario: US-34-S2 Request membership
    Given I am signed in and not a member of the club
    When I select "Request membership"
    Then the request reaches the club administrators

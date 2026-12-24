# GetIn — Requirements Specification v1.2, Appendix A
# Task T-10: acceptance criteria of the user stories below.

Feature: T-10 Activity message board

  # US-23 — Use the activity message board
  # As an approved participant,
  # I want to write on the activity's message board
  # so that I can coordinate details.
  @US-23 @FR-30 @FR-31 @must
  Scenario: US-23-S1 Post a message
    Given I am an approved participant or the organizer of an activity
    When I post a message on its board
    Then the message appears on the open boards of the other members within 10 seconds without a reload

  @US-23 @FR-30 @must
  Scenario: US-23-S2 Not approved
    Given my request for an activity is pending
    When I try to open its message board
    Then access is refused

  # US-37 — Delete messages
  # As a board member,
  # I want to delete my messages within 3 hours, and as an organizer any message on my board at any time,
  # so that mistakes can be removed without erasing older history.
  @US-37 @FR-32.1 @should
  Scenario: US-37-S1 Delete my own message within 3 hours
    Given I posted a message on a board less than 3 hours ago
    When I delete it
    Then it is no longer visible to board members

  @US-37 @FR-32.2 @should
  Scenario: US-37-S2 Organizer deletes a message at any time
    Given I am the organizer of an activity and a participant posted a message more than 3 hours ago
    When I delete that message on the board
    Then it is no longer visible to board members

  @US-37 @FR-32.2 @should
  Scenario: US-37-S3 Other users' messages
    Given I am a participant but not the organizer
    When I try to delete another participant's message
    Then the request is refused

  @US-37 @FR-32.1 @should
  Scenario: US-37-S4 Delete window passed
    Given I am a participant but not the organizer and I posted a message more than 3 hours ago
    When I try to delete my message
    Then the request is refused because the delete window has passed

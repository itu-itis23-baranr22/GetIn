# GetIn — Requirements Specification v1.2, Appendix A
# Task T-15: acceptance criteria of the user stories below.

Feature: T-15 Admin & moderation panel

  # US-29 — Report a listing, message or user
  # As a user,
  # I want to report a listing, message or user
  # so that moderators can deal with problems.
  @US-29 @FR-47.1 @must
  Scenario: US-29-S1 Submit a report
    Given I am signed in
    When I report a message and choose the reason "harassment"
    Then the report appears in the moderation queue with the reason "harassment"

  @US-29 @FR-47.2 @must
  Scenario: US-29-S2 Duplicate report
    Given I have already reported a listing
    When I report the same listing again
    Then I see that my report has already been received

  @US-29 @FR-47.3 @should
  Scenario: US-29-S3 Report a soft-deleted board message
    Given a board message I saw was sent less than 7 days ago and then deleted by its author
    When I report that message
    Then the report is accepted and appears in the moderation queue
    And a message already removed by a moderator cannot be reported

  # US-30 — Review reports and flagged content
  # As a moderator,
  # I want one queue of reports and flagged content, with read-only access to the board of an open case,
  # so that I can judge and resolve them.
  @US-30 @FR-48.1 @must
  Scenario: US-30-S1 Moderation queue
    Given there are flagged items and open reports
    When I open the moderation dashboard
    Then I see each item once, ordered by date, with the content, the reason or class and the reporter

  @US-30 @FR-49.1 @must
  Scenario: US-30-S2 Restore content
    Given a hidden listing that is not inappropriate
    When I restore it
    Then it is visible again and the item leaves the queue

  @US-30 @FR-30 @FR-48.2 @NFR-20 @should
  Scenario: US-30-S3 Moderator reads the board of an open case
    Given an open report or automatic flag exists on a listing or one of its board messages
    When a moderator opens the read-only board view for that case
    Then the moderator sees the conversation in order, including hidden and deleted messages with their status, and cannot post
    And the access is recorded in the moderation audit log

  @US-30 @FR-48.2 @should
  Scenario: US-30-S4 Board access ends when the case is resolved
    Given a moderation case on a board message has been resolved
    When a moderator tries to open the board through that case, or a non-moderator tries to open any moderation board view
    Then access is refused

  # US-31 — Remove content, suspend and ban users
  # As a moderator,
  # I want to remove content and suspend or ban users
  # so that the platform stays safe.
  @US-31 @FR-27.3 @FR-49.2 @must
  Scenario: US-31-S1 Remove a listing
    Given a flagged listing breaks the rules
    When I remove it
    Then it is no longer visible to anyone
    And its author is notified with the reason

  @US-31 @FR-50.1 @FR-50.2 @must
  Scenario: US-31-S2 Suspend a user
    Given a user repeatedly breaks the rules
    When I suspend the user for 7 days
    Then the user cannot sign in until the suspension ends
    And their upcoming listings are cancelled and the participants notified

  @US-31 @FR-50.1 @must
  Scenario: US-31-S3 Ban a user
    Given a user has seriously broken the rules
    When I suspend the user permanently
    Then the user cannot sign in until a moderator reinstates the account

  @US-31 @FR-50.3 @must
  Scenario: US-31-S4 Reinstate a user
    Given a user is suspended
    When I reinstate the account
    Then the user can sign in again

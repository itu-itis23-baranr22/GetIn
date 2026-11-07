# GetIn — Requirements Specification v1.0, Appendix A
# Task T-11: acceptance criteria of the user stories below.

Feature: T-11 Ratings & trust score

  # US-24 — Rate the other attendees (WBS-11.1, WBS-11.2; FR-34, FR-35; UC-14; Must)
  # As an attendee,
  # I want to rate the other attendees with 1 to 5 stars after an activity
  # so that the community knows who is reliable.
  @US-24 @FR-34 @FR-35 @must
  Scenario: US-24-S1 Rate after the activity
    Given an activity I attended has been completed and its attendance is final
    When I give another attendee 4 stars
    Then the rating is stored

  @US-24 @FR-34 @FR-35 @must
  Scenario: US-24-S5 No rating before attendance is final
    Given an activity ended 2 hours ago and the organizer has not marked attendance yet
    When I try to rate another participant
    Then rating is not possible yet

  @US-24 @FR-34 @FR-35 @must
  Scenario: US-24-S2 Blind rating window
    Given the rating window of an activity is open
    When I have submitted my ratings
    Then I cannot see the ratings others gave me until the window closes 72 hours after the end of the activity

  @US-24 @FR-34 @FR-35 @must
  Scenario: US-24-S3 Not an attendee
    Given I was marked as a no-show or did not take part in an activity
    When I try to rate one of its attendees
    Then the rating is refused

  @US-24 @FR-34 @FR-35 @must
  Scenario: US-24-S4 Only one rating per person
    Given I have already rated an attendee
    When I try to rate the same attendee again
    Then the second rating is refused

  # US-25 — Trust score (WBS-11.1, WBS-11.2; FR-35, FR-36, FR-37; UC-15; Must)
  # As a user,
  # I want to see a trust score on each profile
  # so that I can judge how reliable other users are.
  @US-25 @FR-35 @FR-36 @FR-37 @must
  Scenario: US-25-S1 Score from ratings
    Given a user has received at least 3 ratings in closed rating windows
    When their trust score is calculated
    Then it is based on the average of these ratings and shown on their profile on a scale from 0 to 5

  @US-25 @FR-35 @FR-36 @FR-37 @must
  Scenario: US-25-S2 Participant penalties
    Given a participant leaves an activity less than 24 hours before it starts, or is marked as a no-show
    When their trust score is recalculated
    Then a penalty is applied for each such event

  @US-25 @FR-35 @FR-36 @FR-37 @must
  Scenario: US-25-S3 New member
    Given a user has received fewer than 3 ratings
    When I open their profile
    Then their trust score is shown as "New member" instead of a number

  @US-25 @FR-35 @FR-36 @FR-37 @must
  Scenario: US-25-S4 Organizer cancels at the last minute
    Given I organize an activity with approved participants that starts in 10 hours
    When I cancel the activity
    Then a last-minute cancellation is recorded for me as organizer
    And my trust score is lowered

  @US-25 @FR-35 @FR-36 @FR-37 @must
  Scenario: US-25-S5 Organizer cancels early
    Given I organize an activity that starts in 4 days
    When I cancel it
    Then no last-minute cancellation is recorded for me

  @US-25 @FR-35 @FR-36 @FR-37 @must
  Scenario: US-25-S6 Score limits and single penalties
    Given a user has an average rating of 1 and several penalties
    When their trust score is recalculated twice
    Then the score is never below 0 or above 5
    And each cancellation or no-show is penalised only once

  @US-25 @FR-35 @FR-36 @FR-37 @must
  Scenario: US-25-S7 Accepted dispute
    Given a no-show of a user was disputed and the dispute was accepted
    When the trust score is recalculated
    Then the penalty for that no-show is removed

  # US-39 — Mark attendance (WBS-11.1, WBS-11.2; FR-33; UC-14, UC-15; Must)
  # As an organizer,
  # I want to mark each approved participant as attended or no-show after the activity
  # so that only real attendees rate each other and no-shows affect trust.
  @US-39 @FR-33 @must
  Scenario: US-39-S1 Activity completed
    Given an activity's end time has passed
    When the system scheduler runs
    Then the listing is marked as completed
    And I am asked to mark attendance within 24 hours

  @US-39 @FR-33 @must
  Scenario: US-39-S2 Mark a no-show
    Given my activity was completed less than 24 hours ago
    When I mark a participant as no-show
    Then the participant cannot rate or be rated
    And a no-show is recorded for the trust score

  @US-39 @FR-33 @must
  Scenario: US-39-S3 Attendance not marked
    Given I did not mark attendance within 24 hours
    When the 24 hours have passed
    Then all approved participants are treated as attended
    And the rating window opens

  # US-40 — Block a user (WBS-11.1, WBS-11.2; FR-38; UC-14; Should)
  # As a user,
  # I want to block another user
  # so that I do not meet them in activities again.
  @US-40 @FR-38 @should
  Scenario: US-40-S1 Blocked user cannot see my listings
    Given I have blocked a user
    When that user browses or searches listings
    Then my listings are not shown to them

  @US-40 @FR-38 @should
  Scenario: US-40-S2 No new joining of each other's activities
    Given I have blocked a user
    When either of us sends a join request to the other's activity
    Then the request is refused

  @US-40 @FR-38 @should
  Scenario: US-40-S3 Existing participations are kept
    Given the user I block and I are both approved participants of an upcoming activity
    When I block the user
    Then both of us stay participants of that activity
    And only new join requests between us are refused

  # US-42 — Warning badge for frequent cancellations (WBS-11.1, WBS-11.2; FR-54; UC-15; Should)
  # As a participant or organizer,
  # I want to see a warning badge on the profiles of people who often cancel at the last minute or do not show up
  # so that I can avoid planning with unreliable people.
  @US-42 @FR-54 @should
  Scenario: US-42-S1 Badge is shown
    Given a user has 3 last-minute cancellations or no-shows within the last 90 days
    When I open their profile, their join request or their listing
    Then I see the badge "Often cancels" next to their trust score

  @US-42 @FR-54 @should
  Scenario: US-42-S2 Also for organizers
    Given an organizer has cancelled 3 of their activities at the last minute within the last 90 days
    When I open one of their listings
    Then I see the badge "Often cancels" on the organizer

  @US-42 @FR-54 @should
  Scenario: US-42-S3 Badge disappears
    Given a user has the badge "Often cancels"
    When fewer than 3 of their last-minute cancellations and no-shows fall within the last 90 days
    Then the badge is no longer shown

  @US-42 @FR-54 @should
  Scenario: US-42-S4 New members are not marked
    Given a new member has no last-minute cancellations or no-shows
    When I open their profile
    Then I see "New member" and no warning badge

  # US-45 — Dispute an unfair no-show (WBS-11.1, WBS-11.2, WBS-15.2; FR-57; UC-14, UC-19; Should)
  # As a participant,
  # I want to be informed when I am marked as a no-show and to be able to dispute it
  # so that an organizer cannot damage my trust score unfairly.
  @US-45 @FR-57 @should
  Scenario: US-45-S1 Notification of a no-show
    Given an organizer marks me as a no-show
    When the marking is saved
    Then I am notified and can dispute it until the rating window closes

  @US-45 @FR-57 @should
  Scenario: US-45-S2 Dispute accepted
    Given I disputed a no-show with a short explanation
    When a moderator accepts the dispute
    Then the no-show is removed and my trust score is recalculated once, also if the rating window has already closed

  @US-45 @FR-57 @should
  Scenario: US-45-S3 Dispute rejected
    Given I disputed a no-show
    When a moderator rejects the dispute
    Then the no-show stays recorded and I am notified

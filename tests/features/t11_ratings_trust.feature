# GetIn — Requirements Specification v1.2, Appendix A
# Task T-11: acceptance criteria of the user stories below.

Feature: T-11 Ratings & trust score

  # US-24 — Rate the other attendees
  # As an attendee,
  # I want to rate the other attendees
  # so that the community knows who is reliable.
  @US-24 @FR-34.2 @must
  Scenario: US-24-S1 Rate after the activity
    Given an activity I attended has been completed and its attendance is final
    When I give another attendee 4 stars
    Then the rating is stored

  @US-24 @FR-34.1 @must
  Scenario: US-24-S5 No rating before attendance is final
    Given an activity ended 2 hours ago and the organizer has not marked attendance yet
    When I try to rate another participant
    Then rating is not possible yet

  @US-24 @FR-35.1 @must
  Scenario: US-24-S2 Blind rating window
    Given the rating window of an activity is open
    When I have submitted my ratings
    Then I cannot see the ratings others gave me until the window closes 72 hours after the end of the activity

  @US-24 @FR-34.3 @must
  Scenario: US-24-S3 Not an attendee
    Given I was marked as a no-show or did not take part in an activity
    When I try to rate one of its attendees
    Then the rating is refused

  @US-24 @FR-34.2 @must
  Scenario: US-24-S4 Only one rating per person
    Given I have already rated an attendee
    When I try to rate the same attendee again
    Then the second rating is refused

  # US-25 — Trust score
  # As a user,
  # I want to see a trust score on each profile
  # so that I can judge how reliable others are.
  @US-25 @FR-36.1 @must
  Scenario: US-25-S1 Score from ratings
    Given a user has received at least 3 ratings in closed rating windows
    When their trust score is calculated
    Then it is based on the average of these ratings and shown on their profile on a scale from 0 to 5

  @US-25 @FR-36.1 @FR-37.1 @must
  Scenario: US-25-S2 Participant penalties
    Given a participant leaves an activity less than 24 hours before it starts, or is marked as a no-show
    When their trust score is recalculated
    Then a penalty is applied for each such event

  @US-25 @FR-35.2 @must
  Scenario: US-25-S3 New member
    Given a user has received fewer than 3 ratings
    When I open their profile
    Then their trust score is shown as "New member" instead of a number

  @US-25 @FR-37.2 @must
  Scenario: US-25-S4 Organizer cancels at the last minute
    Given I organize an activity with approved participants that starts in 10 hours
    When I cancel the activity
    Then a last-minute cancellation is recorded for me as organizer
    And my trust score is lowered

  @US-25 @FR-37.2 @must
  Scenario: US-25-S5 Organizer cancels early
    Given I organize an activity that starts in 4 days
    When I cancel it
    Then no last-minute cancellation is recorded for me

  @US-25 @FR-36.2 @must
  Scenario: US-25-S6 Score limits and single penalties
    Given a user has an average rating of 1 and several penalties
    When their trust score is recalculated twice
    Then the score is never below 0 or above 5
    And each cancellation or no-show is penalised only once

  @US-25 @FR-36.3 @must
  Scenario: US-25-S7 Accepted dispute
    Given a no-show of a user was disputed and the dispute was accepted
    When the trust score is recalculated
    Then the penalty for that no-show is removed

  @US-25 @FR-37.2 @FR-54.1 @must
  Scenario: US-25-S8 No organizer penalty for automatic minimum-not-reached cancellation
    Given my activity with approved participants was automatically cancelled 3 hours before the start because the minimum number of participants was not reached
    When my trust score and "Often cancels" count are calculated
    Then no last-minute cancellation penalty is recorded for me
    And the automatic cancellation does not count towards the "Often cancels" badge

  # US-39 — Mark attendance
  # As an organizer,
  # I want to mark attendance after the activity
  # so that only real attendees rate each other.
  @US-39 @FR-27.2 @FR-33.1 @FR-33.2 @must
  Scenario: US-39-S1 Activity completed
    Given I organized an activity
    When its end time has passed
    Then the listing is marked as completed
    And I am asked to mark attendance within 24 hours

  @US-39 @FR-33.2 @FR-34.3 @FR-37.1 @must
  Scenario: US-39-S2 Mark a no-show
    Given my activity was completed less than 24 hours ago
    When I mark a participant as no-show
    Then the participant cannot rate or be rated
    And a no-show is recorded for the trust score

  @US-39 @FR-33.3 @FR-34.1 @must
  Scenario: US-39-S3 Attendance not marked
    Given I did not mark attendance within 24 hours
    When the 24 hours have passed
    Then all approved participants are treated as attended
    And the rating window opens

  # US-40 — Block a user
  # As a user,
  # I want to block another user
  # so that we do not meet in activities again.
  @US-40 @FR-38.1 @should
  Scenario: US-40-S1 Blocked user cannot see my listings
    Given I have blocked a user
    When that user browses or searches listings
    Then my listings are not shown to them

  @US-40 @FR-38.2 @should
  Scenario: US-40-S2 No new joining of each other's activities
    Given I have blocked a user
    When either of us sends a join request to the other's activity
    Then the request is refused

  @US-40 @FR-38.3 @should
  Scenario: US-40-S3 Existing participations are kept
    Given the user I block and I are both approved participants of an upcoming activity
    When I block the user
    Then both of us stay participants of that activity
    And only new join requests between us are refused

  # US-42 — Warning badge for frequent cancellations
  # As a user,
  # I want a warning badge on people who often cancel
  # so that I can avoid unreliable people.
  @US-42 @FR-54.1 @should
  Scenario: US-42-S1 Badge is shown
    Given a user has 3 last-minute cancellations or no-shows within the last 90 days
    When I open their profile, their join request or their listing
    Then I see the badge "Often cancels" next to their trust score

  @US-42 @FR-54.1 @should
  Scenario: US-42-S2 Also for organizers
    Given an organizer has cancelled 3 of their activities at the last minute within the last 90 days
    When I open one of their listings
    Then I see the badge "Often cancels" on the organizer

  @US-42 @FR-54.2 @should
  Scenario: US-42-S3 Badge disappears
    Given a user has the badge "Often cancels"
    When fewer than 3 of their last-minute cancellations and no-shows fall within the last 90 days
    Then the badge is no longer shown

  @US-42 @FR-35.2 @should
  Scenario: US-42-S4 New members are not marked
    Given a new member has no last-minute cancellations or no-shows
    When I open their profile
    Then I see "New member" and no warning badge

  # US-45 — Dispute an unfair no-show
  # As a participant,
  # I want to dispute a no-show
  # so that an organizer cannot damage my trust score unfairly.
  @US-45 @FR-27.3 @FR-57.1 @FR-57.2 @should
  Scenario: US-45-S1 Notification of a no-show
    Given an organizer marks me as a no-show
    When the marking is saved
    Then I am notified and can dispute it until the rating window closes

  @US-45 @FR-36.3 @FR-57.3 @FR-57.4 @should
  Scenario: US-45-S2 Dispute accepted
    Given I disputed a no-show with a short explanation
    When a moderator accepts the dispute
    Then the no-show is removed and my trust score is recalculated once, also if the rating window has already closed

  @US-45 @FR-27.3 @FR-57.3 @should
  Scenario: US-45-S3 Dispute rejected
    Given I disputed a no-show
    When a moderator rejects the dispute
    Then the no-show stays recorded and I am notified

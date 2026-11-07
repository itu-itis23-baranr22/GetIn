# GetIn — Requirements Specification v1.0, Appendix A
# Task T-05: acceptance criteria of the user stories below.

Feature: T-05 School email verification

  # US-07 — Verify my university email (WBS-5.1, WBS-5.2; FR-07, FR-08; UC-03; Must)
  # As a student,
  # I want to verify my university email address
  # so that I get a verified-student badge and can join student-only activities.
  @US-07 @FR-07 @FR-08 @must
  Scenario: US-07-S1 Successful verification
    Given I am signed in
    When I enter my university email address (e.g. name@itu.edu.tr)
    And I open the verification link sent to that address
    Then my account is marked as a verified student of that university
    And a verified-student badge is shown on my profile

  @US-07 @FR-07 @FR-08 @must
  Scenario: US-07-S2 Non-university address
    Given I am signed in
    When I enter an email address whose domain is not on the university domain list
    Then I see the error "This is not a recognised university email address"
    And no verification email is sent

  @US-07 @FR-07 @FR-08 @must
  Scenario: US-07-S3 Expired link
    Given I received a verification link more than 24 hours ago
    When I open the link
    Then I see that the link has expired
    And I can request a new link

  # US-08 — Restrict an activity to verified students (WBS-5.1, WBS-6.1; FR-09; UC-04, UC-09; Must)
  # As an organizer,
  # I want to restrict my activity to verified students or to one university
  # so that only trusted members of the student community can join.
  @US-08 @FR-09 @must
  Scenario: US-08-S1 Verified-students-only activity
    Given an activity is restricted to verified students
    When a user without a verified university email sends a join request
    Then the request is rejected with a message explaining the restriction

  @US-08 @FR-09 @must
  Scenario: US-08-S2 One-university activity
    Given an activity is restricted to İTÜ students
    When a verified student of another university sends a join request
    Then the request is rejected
    And a verified İTÜ student can send a join request

  # US-41 — Maintain university email domains (WBS-5.1, WBS-15.1, WBS-15.2; FR-46, FR-52; UC-19; Should)
  # As a moderator,
  # I want to maintain the list of recognised university email domains
  # so that students of new universities can be verified without changing the software.
  @US-41 @FR-46 @FR-52 @should
  Scenario: US-41-S1 Add a domain
    Given "boun.edu.tr" is not on the list
    When I add it
    Then addresses on "boun.edu.tr" are accepted for verification

  @US-41 @FR-46 @FR-52 @should
  Scenario: US-41-S2 Remove a domain
    Given "example.edu" is on the list
    When I remove it
    Then new verification requests for "example.edu" are refused

  @US-41 @FR-46 @FR-52 @should
  Scenario: US-41-S3 Moderation keywords
    Given the automatic classification is unavailable
    When I add a word to the moderation keyword list
    Then new content containing that word is queued for review

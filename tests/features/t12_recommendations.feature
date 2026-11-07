# GetIn — Requirements Specification v1.0, Appendix A
# Task T-12: acceptance criteria of the user stories below.

Feature: T-12 Personalized recommendations (AI)

  # US-26 — Get personalized recommendations (WBS-12.1; FR-39, FR-40; UC-16; Must)
  # As a participant,
  # I want to see activities recommended for me
  # so that I find interesting activities without searching.
  @US-26 @FR-39 @FR-40 @must
  Scenario: US-26-S1 Recommendations from interests and history
    Given I have interests on my profile and have joined activities before
    When I open the home screen
    Then I see up to 10 upcoming listings ranked by similarity to my interests and history

  @US-26 @FR-39 @FR-40 @must
  Scenario: US-26-S2 New user without history
    Given I have interests but have not joined any activity
    When I open the home screen
    Then the recommendations are based on my interests only

  @US-26 @FR-39 @FR-40 @must
  Scenario: US-26-S3 Excluded listings
    Given a listing is full, started, created by me, already joined by me, or created by a user I blocked
    When recommendations are generated
    Then that listing is not recommended

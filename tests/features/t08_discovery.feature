# GetIn — Requirements Specification v1.0, Appendix A
# Task T-08: acceptance criteria of the user stories below.

Feature: T-08 Discovery & search

  # US-16 — Browse and filter listings (WBS-8.1, WBS-8.2, WBS-8.3; FR-18, FR-19; UC-08; Must)
  # As a participant,
  # I want to browse upcoming listings and filter them by category, date, difficulty, cost and distance
  # so that I quickly find activities that suit me.
  @US-16 @FR-18 @FR-19 @must
  Scenario: US-16-S1 Default list
    Given there are open, full, cancelled and already started listings
    When I open "Discover" without filters
    Then I see the open and full listings ordered by start time
    And full listings are marked "Waitlist"
    And cancelled and started listings are not shown

  @US-16 @FR-18 @FR-19 @must
  Scenario: US-16-S2 Combined filters
    Given there are open listings in several categories
    When I filter by category "hiking", difficulty "beginner" and "free"
    Then only listings matching all three filters are shown

  @US-16 @FR-18 @FR-19 @must
  Scenario: US-16-S3 Distance filter
    Given I have chosen my location
    When I set the maximum distance to 10 km
    Then only listings within 10 km of that point are shown

  @US-16 @FR-18 @FR-19 @must
  Scenario: US-16-S4 No results
    Given no listing matches my filters
    When I apply the filters
    Then I see a "No activities found" message with an option to clear the filters

  # US-17 — See nearby activities on a map (WBS-8.1, WBS-8.2, WBS-8.3; FR-20; UC-08; Must)
  # As a participant,
  # I want to see nearby activities on a map
  # so that I can choose activities close to where I am.
  @US-17 @FR-20 @must
  Scenario: US-17-S1 Map around my location
    Given I allow the app to use my location
    When I open the map view
    Then the map is centred on my location
    And listings around me are shown at their approximate positions

  @US-17 @FR-20 @must
  Scenario: US-17-S2 Location not allowed
    Given I do not allow the app to use my location
    When I open the map view
    Then I am asked to choose a point on the map
    And listings around that point are shown

  @US-17 @FR-20 @must
  Scenario: US-17-S3 Marker details
    Given the map shows listings
    When I tap a marker
    Then I see a short summary of the activity with a link to its details

  # US-35 — Search by keyword (WBS-8.1, WBS-8.2, WBS-8.3; FR-21; UC-08; Should)
  # As a participant,
  # I want to search listings by keywords
  # so that I can find a specific activity such as laser tag.
  @US-35 @FR-21 @should
  Scenario: US-35-S1 Keyword search
    Given open listings with "laser tag" in the title or description
    When I search for "laser tag"
    Then only listings containing the keyword are shown

  @US-35 @FR-21 @should
  Scenario: US-35-S2 Keyword with filters
    Given I have set the filter "free"
    When I search for "laser tag"
    Then only free listings containing the keyword are shown

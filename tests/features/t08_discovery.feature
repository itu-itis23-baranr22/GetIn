# GetIn — Requirements Specification v1.2, Appendix A
# Task T-08: acceptance criteria of the user stories below.

Feature: T-08 Discovery & search

  # US-16 — Browse and filter listings
  # As a participant,
  # I want to browse and filter listings
  # so that I quickly find activities that suit me.
  @US-16 @FR-18 @must
  Scenario: US-16-S1 Default list
    Given there are open, full, cancelled and already started listings
    When I open "Discover" without filters
    Then I see the open and full listings ordered by start time
    And full listings are marked "Waitlist"
    And cancelled and started listings are not shown

  @US-16 @FR-19 @must
  Scenario: US-16-S2 Combined filters
    Given there are open listings in several categories
    When I filter by category "hiking", difficulty "beginner" and "free"
    Then only listings matching all three filters are shown

  @US-16 @FR-19 @must
  Scenario: US-16-S3 Distance filter
    Given I have chosen my location
    When I set the maximum distance to 10 km
    Then only listings within 10 km of that point are shown

  @US-16 @FR-19 @must
  Scenario: US-16-S4 No results
    Given no listing matches my filters
    When I apply the filters
    Then I see a "No activities found" message with an option to clear the filters

  @US-16 @FR-60 @should
  Scenario: US-16-S5 Unified "My activities" view
    Given I have upcoming and past activities that I created or joined
    When I open "My activities"
    Then I see separate Upcoming and Past sections with status labels for each activity
    And I can filter by All, Joined and Organized
    And on web "My activities" replaces the separate "My listings" and "My requests" navigation links

  # US-17 — See nearby activities on a map
  # As a participant,
  # I want to see nearby activities on a map
  # so that I can choose ones close to me.
  @US-17 @FR-20.1 @must
  Scenario: US-17-S1 Map around my location
    Given I allow the app to use my location
    When I open the map view
    Then the map is centred on my location
    And listings around me are shown at their approximate positions

  @US-17 @FR-20.2 @NFR-05.2 @must
  Scenario: US-17-S2 Location not allowed
    Given I do not allow the app to use my location
    When I open the map view
    Then I am asked to choose a point on the map
    And listings around that point are shown

  @US-17 @FR-20.1 @must
  Scenario: US-17-S3 Marker details
    Given the map shows listings
    When I tap a marker
    Then I see a short summary of the activity with a link to its details

  @US-17 @FR-20.2 @NFR-05.2 @must
  Scenario: US-17-S4 Explanation before requesting location permission
    Given I tap "Use my location" on Discover or the listing form
    When the app prepares to read my location
    Then it first explains why location is needed and asks me to choose "Continue" or "Not now"
    And if I choose "Not now" or deny permission, no location is read and I can still pick a point on the map

  # US-35 — Search by keyword
  # As a participant,
  # I want to search listings by keyword
  # so that I find a specific activity such as laser tag.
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

# GetIn — Requirements Specification v1.2, Appendix A
# Task T-04: acceptance criteria of the user stories below.

Feature: T-04 User management, authentication & authorization

  # US-01 — Register an account
  # As a visitor,
  # I want to register with my email address and a password
  # so that I can create and join activities.
  @US-01 @FR-01.1 @NFR-19 @must
  Scenario: US-01-S1 Successful registration
    Given I am not registered
    When I submit my name, a valid email address and a password of at least 8 characters
    And I declare that I am at least 18 years old
    And I acknowledge the privacy notice
    Then my account is created with the participant role
    And I am signed in

  @US-01 @FR-01.2 @must
  Scenario: US-01-S2 Email already in use, in any letter case
    Given an account with the email address "deniz@example.com" exists
    When I try to register with "Deniz@Example.com"
    Then I see the error "This email address is already in use"
    And no new account is created

  @US-01 @FR-01.3 @must
  Scenario: US-01-S3 Password too short
    Given I am on the registration form
    When I submit a password with 7 characters
    Then I see that the password must have at least 8 characters
    And no account is created

  @US-01 @FR-58 @must
  Scenario: US-01-S4 Age not declared
    Given I am on the registration form
    When I submit the form without declaring that I am at least 18 years old
    Then no account is created
    And I see that GetIn is only for adults

  # US-02 — Sign in and sign out
  # As a registered user,
  # I want to sign in and sign out
  # so that only I can use my account.
  @US-02 @FR-02.1 @must
  Scenario: US-02-S1 Successful sign-in
    Given I have a registered account
    When I sign in with the correct email address and password
    Then I am signed in
    And I am taken to the home page

  @US-02 @FR-02.1 @must
  Scenario: US-02-S2 Wrong credentials
    Given I have a registered account
    When I sign in with a wrong password
    Then I see the error "Email address or password is wrong"
    And I am not signed in

  @US-02 @NFR-03.1 @must
  Scenario: US-02-S3 Expired session
    Given my session has expired
    When I open a page that requires sign-in
    Then I am asked to sign in again

  @US-02 @FR-02.1 @must
  Scenario: US-02-S4 Letter case of the email address
    Given my account was registered as "deniz@example.com"
    When I sign in with "DENIZ@example.com" and the correct password
    Then I am signed in

  @US-02 @FR-02.3 @FR-02.4 @must
  Scenario: US-02-S5 Too many failed attempts
    Given 5 sign-in attempts for my account failed within the last 15 minutes
    When someone tries to sign in to my account again, even with the correct password
    Then the attempt is refused with "Too many attempts, please try again in 15 minutes"
    And the same message is shown for an email address that is not registered

  @US-02 @FR-02.2 @NFR-03.2 @must
  Scenario: US-02-S6 Sign-out ends the session on the server
    Given I signed out on my phone
    When the session of my phone is used again, for example from a copy
    Then the request is refused

  # US-03 — Role-based access
  # As a user,
  # I want every action to be limited to the roles allowed to perform it
  # so that others cannot change my data.
  @US-03 @FR-03 @NFR-02 @must
  Scenario: US-03-S1 Editing someone else's listing
    Given I am signed in as a participant
    When I try to edit a listing created by another user
    Then the request is refused
    And the listing is not changed

  @US-03 @FR-03 @NFR-02 @must
  Scenario: US-03-S2 Moderator-only function
    Given I am signed in without the moderator role
    When I try to open the moderation dashboard
    Then the request is refused

  @US-03 @FR-03 @NFR-02 @must
  Scenario: US-03-S3 Not signed in
    Given I am not signed in
    When I try to use a function that requires sign-in
    Then the request is refused and I am asked to sign in

  # US-04 — Manage my profile
  # As a user,
  # I want to edit my profile with interests and experience levels
  # so that others know me and I get suitable recommendations.
  @US-04 @FR-04.1 @must
  Scenario: US-04-S1 Add interests with experience levels
    Given I am signed in
    When I add "hiking" with the experience level "intermediate" to my profile
    Then my profile shows "hiking — intermediate"

  @US-04 @FR-04.1 @must
  Scenario: US-04-S2 Update profile details
    Given I am signed in
    When I change my display name and short bio and save
    Then the new values are shown on my profile on web and mobile

  @US-04 @FR-04.1 @must
  Scenario: US-04-S3 Invalid experience level
    Given I am editing an interest
    When I submit an experience level that is not "beginner", "intermediate" or "advanced"
    Then the change is rejected with a validation message

  @US-04 @FR-04.2 @should
  Scenario: US-04-S4 Upload and remove a profile photo
    Given I am signed in on the profile edit page
    When I upload a valid JPEG or PNG image of at most 5 MB
    Then EXIF metadata is stripped and a resized square thumbnail is saved and shown on my profile
    And when I remove my photo or delete my account, the stored image is removed

  @US-04 @FR-04.2 @should
  Scenario: US-04-S5 Invalid or oversized photo file
    Given I am signed in and already have a profile photo
    When I upload a non-image file (even renamed to .jpg) or a file larger than 5 MB
    Then the upload is rejected with an error message
    And my previous profile photo is kept

  # US-05 — View another user's public profile
  # As a participant,
  # I want to see the public profile of other users
  # so that I can decide whether to do an activity with them.
  @US-05 @FR-53.1 @must
  Scenario: US-05-S1 Public profile content
    Given I am signed in
    When I open another user's profile
    Then I see their display name, interests with experience levels, verified-student badge, trust score and any "Often cancels" badge

  @US-05 @FR-53.1 @must
  Scenario: US-05-S2 Private data is hidden
    Given I am signed in
    When I open another user's profile
    Then their email address and location are not shown

  @US-05 @FR-53.2 @must
  Scenario: US-05-S3 Visitors
    Given I am not signed in
    When I open a public listing
    Then I do not see the organizer's profile and I am asked to sign in

  # US-06 — Delete my account
  # As a user,
  # I want to delete my account
  # so that my personal data is no longer stored.
  @US-06 @FR-06.1 @NFR-09.2 @must
  Scenario: US-06-S1 Account deletion
    Given I am signed in
    When I confirm with my password that I want to delete my account
    Then my personal data is removed
    And I can no longer sign in

  @US-06 @FR-06.2 @must
  Scenario: US-06-S2 Organizer with upcoming activities
    Given I am the organizer of an upcoming activity
    When I delete my account
    Then the activity is cancelled
    And its participants are notified

  @US-06 @FR-06.4 @must
  Scenario: US-06-S3 Earlier messages
    Given I have written messages on activity boards
    When I delete my account
    Then my earlier messages are shown as written by "deleted user"

  @US-06 @FR-06.3 @must
  Scenario: US-06-S4 Joined activities
    Given I am an approved participant of an activity that starts in 5 hours
    When I delete my account
    Then I am removed from the activity without a last-minute cancellation
    And the place is offered to the first person on the waitlist

  @US-06 @FR-06.5 @FR-06.6 @must
  Scenario: US-06-S5 Ratings
    Given I have given and received ratings
    When I delete my account
    Then the ratings I received are deleted
    And the ratings I gave still count without my name

  # US-32 — Reset a forgotten password
  # As a registered user,
  # I want to reset a forgotten password
  # so that I keep my account and trust history.
  @US-32 @FR-05.1 @should
  Scenario: US-32-S1 Reset the password
    Given I have a registered account
    When I request a password reset and open the link within 1 hour
    Then I can set a new password
    And I can sign in with the new password

  @US-32 @FR-05.2 @should
  Scenario: US-32-S2 Used or expired link
    Given I have a reset link that was already used or is older than 1 hour
    When I open it
    Then the link is refused and I can request a new one

  @US-32 @FR-02.4 @should
  Scenario: US-32-S3 Unknown email address
    Given no account exists for "unknown@example.com"
    When I request a password reset for "unknown@example.com"
    Then I see the same confirmation message as for a registered address
    And no email is sent

  # US-44 — Banned users cannot reuse their addresses
  # As a moderator,
  # I want banned users unable to reuse their email addresses
  # so that a ban is not easily avoided.
  @US-44 @FR-56.1 @should
  Scenario: US-44-S1 Same email address
    Given a user was banned
    When someone registers with the same email address in any letter case
    Then the registration is refused

  @US-44 @FR-56.2 @should
  Scenario: US-44-S2 Same university address
    Given a banned user had verified "kaan@itu.edu.tr"
    When a new account tries to verify "Kaan@ITU.edu.tr"
    Then the verification is refused

  @US-44 @FR-56.2 @should
  Scenario: US-44-S3 One verified account per university address
    Given "deniz@itu.edu.tr" is verified for one account
    When another account tries to verify the same address
    Then the verification is refused

  @US-44 @FR-56.1 @should
  Scenario: US-44-S4 Ban survives account deletion
    Given a banned user deleted the account
    When someone registers with the same email address
    Then the registration is refused

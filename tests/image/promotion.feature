Feature: Release exactly the Cronicle image that passed both platform checks
  Scenario: The candidate is promoted without rebuilding or changing its index
    Given the tested Cronicle candidate in the disposable registry
    When I promote its digest to the rehearsal alias
    Then the alias resolves to the exact tested index and runs the checked CLI

  Scenario: Restore the previous image without replacing its data volume
    Given the previous public release digest and a synthetic persistent observation
    When the tested candidate replaces the old image and is rolled back
    Then the previous digest and original observation are readable again

  Scenario: An existing release identifier cannot be repointed to rebuilt bytes
    Given the previous public release digest already owns an immutable local tag
    When I try to assign that tag to the new candidate
    Then the request fails and the tag still resolves to the previous digest

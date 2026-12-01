Feature: G3 A hosted model is used only when someone chooses it
  Decision G3: the hosted model (Claude) receives synthetic data only, and
  only during the evaluation and when it is chosen explicitly in the demo.
  So in the product's own configuration it is never the default, it is
  switched off while no key is set, and a draft or handover reaches it only
  when a request names it.

  These scenarios read the product's configuration file, backend/config.yaml.
  No call leaves the machine: where a hosted model would be called, a
  stand-in takes its place and records the call.

  @core @g3_not_default
  Scenario: Without a key, the hosted model is switched off and is not the default
    Given the product's configuration and no API key
    When the system starts with that configuration
    Then the configuration lists at least one hosted model
    And the default language model is not a hosted model
    And every hosted model reports that it is unavailable

  @core @g3_only_when_named
  Scenario: With a key, the hosted model is still used only when a request names it
    Given the product's configuration and an API key
    When the system starts with that configuration, with stand-ins for the hosted models
    And the nurse "ana" drafts an entry for visit "v-01" without naming a model
    And the nurse "maria" opens the handover for client "c-01" in that system
    Then no hosted model was called
    When the nurse "ana" drafts an entry for visit "v-01" naming the hosted model
    Then the hosted model was called for that draft only

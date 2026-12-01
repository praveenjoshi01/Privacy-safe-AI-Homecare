Feature: BO8 A partner can replace a part without breaking the rest
  Each outside part (speech, language model, record store, findings, audit
  log) sits behind a port and is chosen in the configuration file. Replacing
  a part means writing one adapter and naming it in the configuration. No
  core code changes, and every other scenario still passes.

  The scenarios run once per configuration profile in
  backend/tests/acceptance/profiles/. The "fake" profile always runs.

  @core @bo8_config_names
  Scenario: A second language model is added by configuration alone
    Given a configuration that adds a second language model "fake-b"
    When the system starts with that configuration
    Then the system reports the language models "fake, fake-b"
    And the nurse "ana" can draft with the model "fake-b" and the entry names it

  # A profile whose adapter has not been built yet is reported as an
  # expected failure with that reason. Once the adapter exists, the
  # scenario runs the whole suite against it.
  @core @meta @bo8_swap
  Scenario Outline: All scenarios still pass when <part> is replaced
    Given the configuration profile "<profile>"
    When every other scenario is run with that profile
    Then they all pass

    Examples:
      | part                         | profile          |
      | the record store by Postgres | records-postgres |
      | the findings by fixture files| findings-fixtures|
      | the audit log by Postgres    | audit-postgres   |

  # Runs a real local model, so it is left out of everyday runs. Run with:
  #   uv run pytest tests/acceptance -m live
  # Saved replies cannot stand in here: every draft gets a fresh dictation
  # id, so no saved reply matches a scenario's prompt.
  @core @meta @live @bo8_swap_model
  Scenario: All scenarios still pass when the language model is a local model
    Given the configuration profile "model-ollama"
    And every language model in that profile is available
    When every other scenario is run with that profile
    Then they all pass

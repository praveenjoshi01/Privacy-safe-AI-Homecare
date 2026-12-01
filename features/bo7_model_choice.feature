Feature: BO7 The project knows which model to use
  Three language models do the same drafting job on the same synthetic test
  set. A report compares them measure by measure (docs/SPEC.md section 4)
  and recommends one. The comparison uses the product's own drafting path,
  so it measures what the nurse would get.

  @core @bo7_preview
  Scenario: A trial draft reports what each model call took, and saves and logs nothing
    When a trial draft is made for nurse "ana" on visit "v-01" from "Doamna Hilde a dormit prost." in "ro" with the default model
    Then the trial draft reports a drafting call and a translation call by the default model
    And each call reports its attempts and whether the first reply was valid
    And no entry exists for visit "v-01"
    And the audit log has no new records

  # Expected to fail: the test set, runner and report are Wave 2 and Wave 3
  # work in evaluation/.
  @core @expected_failure @bo7_report
  Scenario: The comparison report compares the models measure by measure and recommends one
    Given the model comparison test set in "evaluation"
    When the comparison report is read
    Then it has one table per measure: invented facts, missing facts, source accuracy, German quality, translation fidelity, valid output, speed, cost
    And it recommends one model

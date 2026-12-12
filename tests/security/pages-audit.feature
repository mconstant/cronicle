Feature: Pages dependency findings and unavailable audits have distinct release outcomes
  Scenario Outline: Interpret a dependency audit result
    Given an npm audit with a <result> result
    When the Pages gate evaluates the audit
    Then the exit code is <code> and the outcome contains <message>

    Examples:
      | result      | code | message                    |
      | high        | 23   | Dependency finding         |
      | unavailable | 2    | audit execution error      |
      | clean       | 0    | 0 high, 0 critical         |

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

  Scenario Outline: A nominally successful but malformed audit is an execution error
    Given an npm audit with a <result> result
    When the Pages gate evaluates the audit
    Then the exit code is 2 and the outcome contains audit execution error

    Examples:
      | result             |
      | fractional total   |
      | inconsistent total |
      | missing objects    |
      | invalid finding    |
      | missing count      |

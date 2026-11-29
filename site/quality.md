## Test pyramid

| Layer | What we cover | What to add here |
| --- | --- | --- |
| Watch XCTest UI | Voice capture and review, feedback, Focus Brief, and persistence | A few journeys that need the app and a small display |
| Integration and dynamic security | Docker task and time workflows, bootstrap prompts, and authenticated requests to the running loopback gateway | Persistence, boundaries, and combinations that cross components |
| Fast checks | Swift ledger assertions, Python rules, shell syntax, and Gherkin mapping | Validation, calculations, migration behavior, and cheap edge cases |

Counts and seconds in the CI results come from XCTest and Actions. A failed
test can indicate a product behavior, test timing, or infrastructure issue.
The test layers are a guide to where evidence belongs. Report elapsed CI time
alongside test execution time so simulator startup and packaging costs stay
visible. Record authoring and maintenance time when measured. This release
did not time those activities separately.

### What tests found

| Confirmed finding | Test evidence |
| --- | --- |
| Starting a timer from Focus Brief could leave it below the visible Watch list. Fixed by bringing the timer into view. | [Watch regression and fix](https://github.com/mconstant/cronicle/pull/19) |

Two failures in the first Voice Controls simulator run concerned navigation
timing and test scrolling. They are tracked as fixture issues and excluded
from the product-defect count. Record new confirmed defects with the test run
and the fix or issue URL. Keep tests that cover a distinct defect or critical
user boundary. Move checks to the ledger or HTTP layer when they can prove
the same behavior with less runtime. Revisit slow or flaky cases and keep a small set of
representative combinations across input mode, reviewer decision, and
storage outcome. Run hardware-only scenarios on a physical Watch.

## Code quality and security

- **Ruff** checks Python diagnostics and selected Bandit security rules in the
  CLI and voice gateway. The scoped exclusions cover intentional native CLI
  subprocesses and the gateway’s fixed provider URL.
- **ShellCheck** checks shell errors. Xcode compiles the Swift sources, and
  XCUITest exercises the Watch app.
- **Dynamic security checks** send synthetic requests to a localhost gateway.
  They check authentication, content type and size limits, response schema,
  and handling of a rejected provider result. The provider is a test double.
- **Dependencies** are locked for the website and Gherkin harness.
- **Device checks** cover real microphone boundaries, haptics, VoiceOver,
  and spoken interpretation with the configured service.

The scans apply to the stated code and loopback surface. Device behavior,
third-party transcription, and any deployed gateway have their own checks.
[CI runs](https://github.com/mconstant/cronicle/actions)

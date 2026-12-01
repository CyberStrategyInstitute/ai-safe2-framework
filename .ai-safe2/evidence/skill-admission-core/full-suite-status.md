# Full repository suite status

The complete repository test command was run in the local Windows environment.
It did not pass: 701 failed, 1,789 passed, 32 skipped, and 20 errors in 284.50
seconds.

Failures were spread across existing modules and included invalid UTF-8 or TOML
reads in this environment, missing example-test dependencies such as
`requests`, secure I/O and temporary-directory behavior, and other unrelated
components. No clean baseline comparison was run, so this evidence does not
label every failure as pre-existing.

The focused admission and schema suite is green, but the full-repository gate
is failed and must remain visible to reviewers.


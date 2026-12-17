# Full repository suite status

The complete repository test command was run in the local Windows environment.
It did not pass: 701 failed, 1,789 passed, 32 skipped, and 20 errors in 284.50
seconds.

The same command at exact base revision `bcebf4d` reported 700 failed, 1,777
passed, 31 skipped, and 20 errors in 288.89 seconds. The branch's one additional
failure was
`test_dependency_sequence_and_duplicate_governance_ids_are_rejected`; it passed
on immediate isolated rerun on both base and branch. After that rerun, the
persistent failure identifiers in each worktree matched.

The added admission test file contributes 12 passes and one Windows
symbolic-link privilege skip. No persistent branch-only failure was detected.
The common failures include invalid UTF-8 or TOML reads in this environment,
missing example-test dependencies such as `requests`, secure I/O and
temporary-directory behavior, and other existing components.

The focused admission and schema suite is green and the comparison did not find
a persistent regression. The full-repository gate remains failed on both
revisions and must stay visible to reviewers.


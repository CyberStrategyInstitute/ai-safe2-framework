# AI SAFE² CLI 1.2.1

[CLI](README.md) | [Release record](releases/1.2.1.json) | [Package history](https://pypi.org/project/ai-safe2/#history)

The stdio and HTTP wrappers enforce a reviewed catalog digest with
`--approved-catalog`. In pinned block mode, wait for a complete tools/list
response before calling a listed tool. Drift stops further calls in that
session. Previously the wrapper withheld the changed list without stopping
later calls. A first-seen pin alone resets on restart.

Review all catalog fields and supply the digest from operator-controlled
configuration. Use one trust context per process. Pagination is unsupported.
Existing queued work, unannounced server behavior and changes outside the
catalog need independent authorization at the destination. Keep the last
approved configuration for rollback and hold affected tools during rollback.

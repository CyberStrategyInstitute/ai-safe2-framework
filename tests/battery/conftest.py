# The battery is a standalone harness (tests/battery/run.py), not a pytest suite.
# Its fixtures include deliberately hostile code and servers; never collect them.
# test_dependency_audit.py is an ordinary pytest module and is collected with tests/.
collect_ignore_glob = ["area_*.py", "core.py", "run.py", "fixtures", "fixtures/*"]

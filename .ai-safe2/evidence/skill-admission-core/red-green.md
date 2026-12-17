# Contract-first red and green evidence

The branch added executable contracts and adversarial tests for the admission
boundary, then implemented the schemas, CLI, signing, and verification logic
until the focused suite passed. A later race review added tests that mutate the
candidate during the gate; both issuance and verification now fail closed.

The focused final state is 18 passed and 1 privilege-dependent skip. The full
repository state remains failed and is recorded separately.


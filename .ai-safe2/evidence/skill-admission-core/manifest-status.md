# Manifest and evidence integration status

All seven new schemas are registered in the SAFE2 contract registry and package
manifest. The evidence-manifest registry recognizes the admission verification
result, not the receipt alone, so a signed receipt is not treated as current
enforcement evidence.

The existing heterogeneous evidence-manifest test did not pass in this Windows
environment because the existing bounded reader returned `ValueError` for its
temporary discovery and friction artifacts. The admission mapping itself is a
single registry addition, but integrated manifest coverage remains failed until
that environment issue is resolved or reproduced in CI.


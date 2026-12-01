# Failing case of S15: an import block in the root. It would try to import at
# every plan, including a plan of the default path, where nothing exists to
# import. The blocks live in imports.tf.example, outside the root.
# package: tofu_existing
# expect: an import block is active in the root

resource "google_compute_network" "main" {
  count = 1
  name  = "demo"
}

import {
  to = google_compute_network.main[0]
  id = "projects/p/global/networks/demo"
}

# One-shot adoption of the Home Assistant Access config that was built by hand in
# the dashboard (found 2026-12-07 while tfvars still said `access = false`).
# Importing rather than recreating keeps the gate up the whole time.
#
# Delete this file once it has applied - an import block for something already
# in state is a no-op, so leaving it is harmless, just noise.

import {
  to = cloudflare_zero_trust_access_application.app["ha"]
  id = "accounts/${var.account_id}/42a8a5d4-b26a-4e95-852b-0a4b72430ffc"
}

import {
  to = cloudflare_zero_trust_access_application.bypass_paths["ha"]
  id = "accounts/${var.account_id}/fab47783-6c93-4ad5-a56e-acfddbd61aa4"
}

import {
  to = cloudflare_zero_trust_access_policy.home_network_bypass
  id = "${var.account_id}/6a2927f9-77f4-4690-88e6-f66f12754c09"
}

import {
  to = cloudflare_zero_trust_access_policy.bypass_everyone
  id = "${var.account_id}/be0a73a0-7433-4b82-b29f-c92d46e31bb5"
}

# Runs with mocked providers: no Google account or credentials needed.
mock_provider "google" {}

# Realistic identifiers so the provider's own format checks run against them.
override_resource {
  target = google_service_account.runtime
  values = {
    name  = "projects/demo-project/serviceAccounts/go-relay-run@demo-project.iam.gserviceaccount.com"
    email = "go-relay-run@demo-project.iam.gserviceaccount.com"
  }
}

override_resource {
  target = google_service_account.deployer
  values = {
    name  = "projects/demo-project/serviceAccounts/go-relay-deploy@demo-project.iam.gserviceaccount.com"
    email = "go-relay-deploy@demo-project.iam.gserviceaccount.com"
  }
}

override_resource {
  target = google_iam_workload_identity_pool.github
  values = {
    name = "projects/123456789/locations/global/workloadIdentityPools/github"
  }
}

variables {
  project_id = "demo-project"
  image      = "us-west1-docker.pkg.dev/demo-project/relay/go-relay:0.1.0"
}

run "runtime_identity_and_probes" {
  command = apply

  assert {
    condition     = google_cloud_run_v2_service.relay.template[0].service_account == google_service_account.runtime.email
    error_message = "Cloud Run must run as the dedicated runtime service account."
  }
  assert {
    condition     = google_cloud_run_v2_service.relay.template[0].containers[0].startup_probe[0].http_get[0].path == "/health"
    error_message = "Startup probe must hit /health."
  }
  assert {
    condition     = google_cloud_run_v2_service.relay.template[0].containers[0].liveness_probe[0].http_get[0].path == "/health"
    error_message = "Liveness probe must hit /health."
  }
  assert {
    condition     = google_cloud_run_v2_service.relay.template[0].scaling[0].min_instance_count == 0
    error_message = "Scale to zero when idle."
  }
}

run "hmac_secret_comes_from_secret_manager" {
  command = apply

  assert {
    condition = alltrue([
      for e in google_cloud_run_v2_service.relay.template[0].containers[0].env :
      length(e.value_source) == 1 && (e.value == null ? "" : e.value) == "" && e.value_source[0].secret_key_ref[0].secret == google_secret_manager_secret.hmac.secret_id if e.name == "RELAY_HMAC_SECRET"
    ])
    error_message = "RELAY_HMAC_SECRET must be a Secret Manager reference, never a plain value."
  }
  assert {
    condition     = google_secret_manager_secret_iam_member.runtime_reads_hmac.member == "serviceAccount:${google_service_account.runtime.email}"
    error_message = "Only the runtime identity may read the secret."
  }
}

run "public_invoker_toggle" {
  command = apply
  variables {
    public = false
  }
  assert {
    condition     = length(google_cloud_run_v2_service_iam_member.public_invoker) == 0
    error_message = "No allUsers binding when public = false."
  }
}

run "deployer_is_least_privilege" {
  command = apply

  assert {
    condition     = length(setintersection(local.deployer_project_roles, toset(["roles/owner", "roles/editor", "roles/run.admin"]))) == 0
    error_message = "Deployer must not hold owner, editor or run.admin."
  }
  assert {
    condition     = strcontains(google_iam_workload_identity_pool_provider.github.attribute_condition, "AugustusTheGuy/automation-starter-kits") && strcontains(google_iam_workload_identity_pool_provider.github.attribute_condition, "refs/heads/main")
    error_message = "Only this repository's main branch may mint deploy tokens."
  }
}

run "rejects_latest_tag" {
  command = plan
  variables {
    image = "us-west1-docker.pkg.dev/demo-project/relay/go-relay:latest"
  }
  expect_failures = [var.image]
}

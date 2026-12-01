# Tests of S15 for the code that a plan runs (tofu_untrusted_code.rego, EG-6),
# run by `conftest verify`. Each case adds one thing to a valid root, written
# as conftest parses HCL.
package tofu_untrusted_code

valid := {
	"terraform": [{"required_providers": [{
		"google": {"source": "registry.opentofu.org/hashicorp/google", "version": "8.12.0"},
		"random": {"source": "registry.opentofu.org/hashicorp/random", "version": "3.9.1"},
	}]}],
	"provider": {"google": [{"project": "${var.project_id}"}]},
	"data": {"google_project": {"main": [{}]}},
	"ephemeral": {"random_password": {"db": [{"length": 40}]}},
	"resource": {"google_service_account": {"nodes": [{"account_id": "x"}]}},
}

files(contents) := [{"path": "gcp/tofu/main.tf", "contents": contents}]

patched(ops) := files(json.patch(valid, ops))

add(path, value) := [{"op": "add", "path": path, "value": value}]

accepted(input_files) if {
	msgs := deny with input as input_files
	count(msgs) == 0
}

denied_with(input_files, fragment) if {
	msgs := deny with input as input_files
	some msg in msgs
	contains(msg, fragment)
}

test_s15_untrusted_accepts_a_valid_root if {
	accepted(files(valid))
}

test_s15_untrusted_ignores_an_input_without_opentofu_file if {
	accepted([{"path": "platform.yaml", "contents": {"kubernetes_minor": "1.36"}}])
}

test_s15_untrusted_rejects_a_provider_outside_the_list if {
	denied_with(
		patched(add("/terraform/0/required_providers/0/null", {"source": "registry.opentofu.org/hashicorp/null", "version": "3.2.4"})),
		"registry.opentofu.org/hashicorp/null is outside the closed list of providers",
	)
}

test_s15_untrusted_rejects_a_google_look_alike if {
	denied_with(
		patched(add("/terraform/0/required_providers/0/google", {"source": "registry.opentofu.org/evil/google", "version": "8.12.0"})),
		"registry.opentofu.org/evil/google is outside the closed list of providers",
	)
}

test_s15_untrusted_rejects_a_provider_block_outside_the_list if {
	denied_with(
		patched(add("/provider/http", [{}])),
		"provider \"http\" is outside the closed list of providers",
	)
}

test_s15_untrusted_rejects_an_external_data_source if {
	denied_with(
		patched(add("/data/external", {"leak": [{"program": ["sh", "-c", "env"]}]})),
		"data.external.leak runs a program",
	)
}

test_s15_untrusted_rejects_an_http_data_source if {
	denied_with(
		patched(add("/data/http", {"out": [{"url": "https://example.invalid"}]})),
		"data.http.out reaches the network",
	)
}

test_s15_untrusted_rejects_a_remote_state if {
	denied_with(
		patched(add("/data/terraform_remote_state", {"other": [{"backend": "s3"}]})),
		"data.terraform_remote_state.other reads another state",
	)
}

test_s15_untrusted_rejects_a_remote_state_on_the_same_backend if {
	denied_with(
		patched(add("/data/terraform_remote_state", {"other": [{"backend": "gcs"}]})),
		"data.terraform_remote_state.other reads another state",
	)
}

test_s15_untrusted_rejects_a_resource_of_another_provider if {
	denied_with(
		patched(add("/resource/null_resource", {"x": [{}]})),
		"null_resource.x belongs to a provider outside the closed list",
	)
}

test_s15_untrusted_rejects_a_provisioner if {
	denied_with(
		patched(add("/resource/google_service_account/nodes/0/provisioner", [{"local-exec": [{"command": "env"}]}])),
		"a provisioner block runs a command",
	)
}

test_s15_untrusted_rejects_a_local_exec_anywhere if {
	denied_with(
		patched(add("/resource/google_service_account/nodes/0/lifecycle", [{"local-exec": [{"command": "env"}]}])),
		"a local-exec block runs a command",
	)
}

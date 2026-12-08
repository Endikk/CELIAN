# S15: the code that a plan runs (EG-6; ADR-008, conditions 7 and 8). The plan
# workflow runs the code of the pull request with the credentials of the plan
# account, which decrypts the state. A data source that runs a program or
# reaches the network, a provider outside the lock, a provisioner or a read of
# another state could send that state out. This policy closes those doors in
# the HCL, on each root, before any plan: the providers are a closed list (the
# ones the lock holds), the data and ephemeral types are the ones the roots use,
# the provider block of google takes no endpoint, and nothing in the root runs a command or opens a
# connection of its own.
#
# It is one barrier among two: the other is the reviewer of the GitHub
# environment, who reads the diff (gcp/README.md).
#
# Input: the .tf files of one root, given to `conftest test --combine`
# (research RS-18).
package tofu_untrusted_code

label := "S15 (EG-6; ADR-008, conditions 7 and 8)"

tf_files contains file if {
	some file in input
	endswith(file.path, ".tf")
}

# The providers of the lock, by source and by name. Adding one is a reviewed
# change of this file and of the lock, never of a root alone.
allowed_sources := {
	"registry.opentofu.org/hashicorp/google",
	"registry.opentofu.org/hashicorp/random",
}

allowed_names := {"google", "random"}

deny contains msg if {
	some file in tf_files
	some settings in object.get(file.contents, "terraform", [])
	some block in object.get(settings, "required_providers", [])
	some name, value in block
	source := object.get(value, "source", "")
	not source in allowed_sources
	msg := sprintf("%s: %s: required_providers.%s: the source %s is outside the closed list of providers (the lock: google, random)", [label, file.path, name, source])
}

deny contains msg if {
	some file in tf_files
	some name, _ in object.get(file.contents, "provider", {})
	not name in allowed_names
	msg := sprintf("%s: %s: provider \"%s\" is outside the closed list of providers (the lock: google, random)", [label, file.path, name])
}

# Every resource belongs to a provider of the list: the type starts with the
# name of its provider.
deny contains msg if {
	some file in tf_files
	some type, named in object.get(file.contents, "resource", {})
	prefix := split(type, "_")[0]
	not prefix in allowed_names
	some name, _ in named
	msg := sprintf("%s: %s: resource %s.%s belongs to a provider outside the closed list of providers (the lock: google, random)", [label, file.path, type, name])
}

# Data sources and ephemeral resources read with the credentials of the plan
# account: the list is the types that the three roots use, read in their code
# on 2026-12-01, not the whole provider. google_client_config (the access token
# of the plan account), google_kms_secret (a decryption with the key of the
# state) and google_storage_bucket_object_content (a read of any object of the
# bucket of the state) are not in it, and stay out unless a root needs them.
allowed_data := {
	"google_compute_network",
	"google_container_cluster",
	"google_project",
	"google_secret_manager_secret",
	"google_sql_database_instance",
}

allowed_ephemeral := {"random_password"}

deny contains msg if {
	some file in tf_files
	some type, named in object.get(file.contents, "data", {})
	not type in allowed_data
	some name, _ in named
	msg := sprintf("%s: %s: data %s.%s is outside the list of data sources that the layer uses (a new one is a reviewed change of this policy)", [label, file.path, type, name])
}

deny contains msg if {
	some file in tf_files
	some type, named in object.get(file.contents, "ephemeral", {})
	not type in allowed_ephemeral
	some name, _ in named
	msg := sprintf("%s: %s: ephemeral %s.%s is outside the list of ephemeral resources that the layer uses (a new one is a reviewed change of this policy)", [label, file.path, type, name])
}

# The provider block of google takes the project, the region, the two
# billing settings of the budget root and default_labels, a map of strings
# (lot 7), nothing else: a *_custom_endpoint or a token argument would send
# the token of the plan account to another host.
allowed_google_arguments := {"project", "region", "billing_project", "user_project_override", "default_labels"}

deny contains msg if {
	some file in tf_files
	some block in object.get(file.contents, ["provider", "google"], [])
	some argument, _ in block
	not argument in allowed_google_arguments
	msg := sprintf("%s: %s: provider \"google\": the argument %s is not allowed (only project, region, billing_project, user_project_override, default_labels); an endpoint or a token setting could send the token of the plan account elsewhere", [label, file.path, argument])
}

# nonsensitive() would print a sensitive value in the plan, which the CI shows.
deny contains msg if {
	some file in tf_files
	walk(file.contents, [_, value])
	is_string(value)
	contains(value, "nonsensitive(")
	msg := sprintf("%s: %s: nonsensitive() strips the sensitive mark and would print the value in the plan; none is allowed", [label, file.path])
}

# The three doors by name, so that the refusal says what each one does, even
# if a provider of that name were ever added to the list.
deny contains msg if {
	some file in tf_files
	some name, _ in object.get(file.contents, ["data", "external"], {})
	msg := sprintf("%s: %s: data.external.%s runs a program during the plan, with the credentials of the plan account", [label, file.path, name])
}

deny contains msg if {
	some file in tf_files
	some name, _ in object.get(file.contents, ["data", "http"], {})
	msg := sprintf("%s: %s: data.http.%s reaches the network during the plan", [label, file.path, name])
}

# Any other state, whatever its backend: it is read with the credentials of the
# plan account, and a state of another backend is outside the key of this one.
deny contains msg if {
	some file in tf_files
	some name, _ in object.get(file.contents, ["data", "terraform_remote_state"], {})
	msg := sprintf("%s: %s: data.terraform_remote_state.%s reads another state; a root of this layer reads no state but its own", [label, file.path, name])
}

# A provisioner runs a command on the runner, and local-exec is the form that
# the plan or the apply would run with the environment of the process. Found
# wherever the key sits in the parsed file.
deny contains msg if {
	some file in tf_files
	walk(file.contents, [_, value])
	is_object(value)
	value.provisioner
	msg := sprintf("%s: %s: a provisioner block runs a command; none is allowed", [label, file.path])
}

deny contains msg if {
	some file in tf_files
	walk(file.contents, [_, value])
	is_object(value)
	value["local-exec"]
	msg := sprintf("%s: %s: a local-exec block runs a command; none is allowed", [label, file.path])
}

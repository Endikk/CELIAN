# S23: the Renovate configuration of the generated project, renovate.json,
# keeps the update rules of the constitution and of the ADRs (spec 001, plan,
# matrix S23). The delay of the constitution (principle VI) lives in package
# renovate_delay; this package holds the rules that follow platform.yaml:
# - the postgres image stays on the postgres_major of platform.yaml
#   (ADR-012, condition 5);
# - the kind node image stays on the kubernetes_minor of platform.yaml, and
#   kind and its node image share one group (ADR-004, version rule, point 5);
# - the cache image stays on the patches of the cache_engine_line of
#   platform.yaml, in the Alpine variant (ADR-015, conditions 2, 9 and 16);
# - the runtime image of the API stays in the noble-chiseled variant
#   (ADR-018, condition 4);
# - the charts and the controller image of Envoy Gateway share one group
#   (ADR-005, updates, point 2);
# - no other entry, manager or top setting decides the branch of an update,
#   so that nothing splits those two pairs;
# - in CELIAN only, the Python package of cli/ keeps Copier below 10 and Jinja2
#   at 3.1.6 or above, and the lock, the pyproject.toml of cli/ and the pins
#   of the Python hooks share one group (spec 002, T008);
# - in CELIAN only, an entry may keep nginx on its stable branch, in the
#   alpine-slim variant (BENCH-005), and one may keep Npgsql on its major 10
#   (ADR-024);
# - Task and conftest, pinned in tests/tools/install.sh next to
#   platform.yaml, and kind, pinned in local/scripts/lib/preflight-checks.sh,
#   keep their custom manager; the node image of local/kind/cluster.yaml,
#   the zot image of local/tasks/, the images of local/data/ and the proxy
#   image of local/platform/ keep theirs; customManagers holds only those two
#   and the one of the
#   _IMAGE variables of the workflows, and the regex managers see tests/,
#   which config:recommended hides (research RS-17).
#
# Input: renovate.json and platform.yaml, given to `conftest test --combine`,
# a list of objects with a `path` and the parsed `contents` (research RS-18).
# Package renovate_delay checks the shape of renovate.json; this one reads it
# through renovate_delay.config.
# Renovate never reads this file in CELIAN (research RS-17): these policies
# and the validator run by X01 are its only checks. The Renovate of CELIAN
# reads the renovate.json of CELIAN, and applies it to the files of golden/:
# that file carries the same entries, and scripts/renovate/check-renovate.sh
# runs this package on it, against golden/<name>/platform.yaml. Neither
# check can tell whether a manager of Renovate finds each image; the steps
# that write those files give Renovate a way to find them.
package renovate_rules

import data.renovate_delay

label := "S23 (FR-013)"

label_postgres := "S23 (FR-013; ADR-012, condition 5)"

label_kind := "S23 (FR-013; ADR-004, version rule, point 5)"

label_envoy := "S23 (FR-013; ADR-005, updates, point 2)"

label_versions := "S23 (FR-013; ADR-004, version rule, point 5; ADR-012, condition 5; ADR-015, condition 2)"

label_cache := "S23 (FR-013; ADR-015, conditions 2, 9 and 16)"

label_tools := "S23 (FR-013; research RS-17)"

label_pairs := "S23 (FR-013; ADR-004, version rule, point 5; ADR-005, updates, point 2)"

# Names under which Renovate may report each image or release: with or
# without the registry, as the file it reads writes them.
postgres_names := {"postgres", "library/postgres", "docker.io/library/postgres"}

node_names := {"kindest/node", "docker.io/kindest/node"}

kind_pair_names := node_names | {"kubernetes-sigs/kind"}

envoy_names := {
	"envoyproxy/gateway",
	"envoyproxy/gateway-helm",
	"envoyproxy/gateway-crds-helm",
	"docker.io/envoyproxy/gateway",
	"docker.io/envoyproxy/gateway-helm",
	"docker.io/envoyproxy/gateway-crds-helm",
}

cache_names := {"valkey/valkey", "docker.io/valkey/valkey"}

# The four controllers of Flux (ADR-010, condition 6), named by their registry.
# Not among the watched names below: ghcr.io gives Renovate no release date, so the
# entry of ADR-016 catches them on purpose, and each update waits for a person.
# They move in one PR, and nothing else sets a group name for them.
flux_names := {
	"ghcr.io/fluxcd/source-controller",
	"ghcr.io/fluxcd/kustomize-controller",
	"ghcr.io/fluxcd/helm-controller",
	"ghcr.io/fluxcd/notification-controller",
}

# kubectl, pinned in tests/tools/install.sh under the depName of the
# Kubernetes releases (github-releases).
kubectl_names := {"kubernetes/kubernetes"}

# Betterleaks, pinned in tests/tools/install.sh under its depName (github-releases).
# It stays on the branch v1 (ADR-017, condition 9).
betterleaks_names := {"betterleaks/betterleaks"}

# The runtime image of the API, in the Dockerfile of src/Api (ADR-018).
api_names := {"mcr.microsoft.com/dotnet/aspnet"}

watched_names := ((((postgres_names | kind_pair_names) | envoy_names) | cache_names) | kubectl_names) | betterleaks_names

platform_files contains file if {
	some file in input
	regex.match(`(^|/)platform\.yaml$`, file.path)
}

config := renovate_delay.config

platform := file.contents if {
	count(platform_files) == 1
	some file in platform_files
	is_object(file.contents)
}

rules := renovate_delay.rules

# allowedVersions that platform.yaml implies, as Renovate reads a regular
# expression: between two slashes (research RS-18).
expected_postgres := sprintf("/^%s\\./", [platform.postgres_major]) if {
	is_string(platform.postgres_major)
}

expected_node := sprintf("/^v%s\\./", [replace(platform.kubernetes_minor, ".", "\\.")]) if {
	is_string(platform.kubernetes_minor)
}

# The cache image: the patches of the line, Alpine variant alone (ADR-015,
# conditions 2 and 9): "/^9\\.1\\.[0-9]+-alpine$/" for cache_engine_line "9.1".
expected_cache := sprintf("/^%s\\.[0-9]+-alpine$/", [replace(platform.cache_engine_line, ".", "\\.")]) if {
	is_string(platform.cache_engine_line)
}

# kubectl of the CI stays on the minor of platform.yaml, like the node image.
# The pattern accepts a leading v: the manager of install.sh strips it, the
# githubActionsVersions preset that reads the workflow of CELIAN does not.
expected_kubectl := sprintf("/^v?%s\\./", [replace(platform.kubernetes_minor, ".", "\\.")]) if {
	is_string(platform.kubernetes_minor)
}

# The runtime image of the API: the noble-chiseled variant alone, whatever
# the version (ADR-018, condition 4). Renovate reads the text after the first
# hyphen of a tag as a compatibility indicator, which implies that it keeps
# the suffix; this entry makes it explicit and refuses the bare tag, -extra
# and -composite.
expected_api := "/^[0-9]+\\.[0-9]+\\.[0-9]+-noble-chiseled$/"

# Betterleaks stays on the branch v1: 2.0.0 changes the command line and misses
# the Postgres URL with a password that 1.10.1 finds (ADR-017, condition 9).
# The pattern accepts a leading v, as for kubectl.
expected_betterleaks := "/^v?1\\./"

# Shape of the input.

deny contains msg if {
	count(platform_files) != 1
	msg := sprintf("%s: expected one platform.yaml among the checked files, found %v", [label, count(platform_files)])
}

# Matching of package names. An entry of matchPackageNames catches a name
# when it is that name (Renovate compares exact names without case), or a
# regular expression between slashes that matches it (research RS-18).
# Other globs and negated patterns catch nothing here: the entries that S23
# relies on may not hold them (own_pattern).

regex_body(pattern) := substring(pattern, 1, count(pattern) - 2) if {
	startswith(pattern, "/")
	endswith(pattern, "/")
	count(pattern) > 2
}

regex_body(pattern) := concat("", ["(?i)", substring(pattern, 1, count(pattern) - 3)]) if {
	startswith(pattern, "/")
	endswith(pattern, "/i")
	count(pattern) > 3
}

catches(rule, name) if {
	some pattern in object.get(rule, "matchPackageNames", [])
	is_string(pattern)
	lower(pattern) == lower(name)
}

catches(rule, name) if {
	some pattern in object.get(rule, "matchPackageNames", [])
	is_string(pattern)
	regex.match(regex_body(pattern), name)
}

catches_any(rule, names) if {
	some name in names
	catches(rule, name)
}

for_docker(rule) if not rule.matchDatasources

for_docker(rule) if "docker" in rule.matchDatasources

for_github_releases(rule) if not rule.matchDatasources

for_github_releases(rule) if "github-releases" in rule.matchDatasources

grouped(rule) if {
	is_string(rule.groupName)
	rule.groupName != ""
}

# Entries that S23 relies on hold nothing else than these keys. Renovate
# applies an entry only when every criterion in it matches
# (lib/util/package-rules/index.ts, lines 28 to 46, Renovate 44.247.1): one
# more criterion, such as matchFileNames, matchUpdateTypes or
# matchCurrentVersion, could make the entry match nothing while catches()
# still finds the names in it.
guard_keys := {"description", "matchDatasources", "matchPackageNames", "allowedVersions"}

group_keys := {"description", "matchDatasources", "matchPackageNames", "groupName"}

# A pattern that catches() reads in full: a regular expression between
# slashes, or one of `names`. Renovate reads any other string as a glob,
# through minimatch without case, or as an exclusion when it starts with !
# (lib/util/string-match.ts, lines 11 to 27 and 48 to 57, Renovate 44.247.1);
# it reads "/" and "//" as an empty regular expression, which catches every
# name (lines 73 to 92).
own_pattern(pattern, _) if {
	is_string(pattern)
	is_string(regex_body(pattern))
}

own_pattern(pattern, names) if {
	is_string(pattern)
	lower(pattern) in names
}

# rule holds only keys of `allowed`, and in matchPackageNames only patterns
# that catches() reads in full.
plain(rule, allowed, names) if {
	is_object(rule)
	every key, _ in rule {
		key in allowed
	}
	is_array(rule.matchPackageNames)
	every pattern in rule.matchPackageNames {
		own_pattern(pattern, names)
	}
}

guard_rule(rule, names, expected) if {
	plain(rule, guard_keys, names)
	for_docker(rule)
	every name in names {
		catches(rule, name)
	}
	rule.allowedVersions == expected
}

postgres_entry(rule) if guard_rule(rule, postgres_names, expected_postgres)

node_entry(rule) if guard_rule(rule, node_names, expected_node)

cache_entry(rule) if guard_rule(rule, cache_names, expected_cache)

api_entry(rule) if guard_rule(rule, api_names, expected_api)

kubectl_entry(rule) if {
	plain(rule, guard_keys, kubectl_names)
	for_github_releases(rule)
	every name in kubectl_names {
		catches(rule, name)
	}
	rule.allowedVersions == expected_kubectl
}

betterleaks_entry(rule) if {
	plain(rule, guard_keys, betterleaks_names)
	for_github_releases(rule)
	every name in betterleaks_names {
		catches(rule, name)
	}
	rule.allowedVersions == expected_betterleaks
}

guard_entry(rule) if betterleaks_entry(rule)

guard_entry(rule) if kubectl_entry(rule)

guard_entry(rule) if postgres_entry(rule)

guard_entry(rule) if node_entry(rule)

guard_entry(rule) if cache_entry(rule)

guard_entry(rule) if api_entry(rule)

group_rule(rule, names) if {
	plain(rule, group_keys, names)
	grouped(rule)
	every name in names {
		catches(rule, name)
	}
}

# catches() reads neither globs nor matchDepNames, so a later entry could
# take an image back through them, such as {"matchPackageNames": ["*"],
# "allowedVersions": "/.*/"}. Only the three entries of S23 set allowedVersions;
# Renovate reads it in packageRules only (lib/config/options/index.ts).
deny contains msg if {
	some i, rule in rules
	is_object(rule)
	"allowedVersions" in object.keys(rule)
	not guard_entry(rule)
	msg := sprintf("%s: packageRules[%v] sets allowedVersions; only the postgres, node, cache, kubectl, Betterleaks and API runtime image entries set it, and in CELIAN the Copier, Jinja2, nginx and Npgsql ones, with no other key than %s, and only regexes or their own names as patterns", [label_versions, i, concat(", ", guard_keys)])
}

# An entry that turns updates off is refused in package renovate_delay,
# whatever it catches.

# Keys that decide the branch of an update, hence its PR. Renovate puts the
# updates of one branch name in one PR
# (lib/workers/repository/updates/branchify.ts, lines 47 to 49), and builds
# that name from these keys (lib/workers/repository/updates/branch-name.ts,
# lines 59 to 159), groupSlug following the last groupName
# (lib/util/package-rules/index.ts, lines 69 to 74). The last four are legacy
# names that Renovate turns into one of them
# (lib/config/migrations/migrations-service.ts, lines 103 to 105;
# lib/config/migrations/custom/separate-major-release-migration.ts).
branch_keys := {
	"groupName",
	"groupSlug",
	"group",
	"branchName",
	"branchTopic",
	"branchPrefix",
	"additionalBranchPrefix",
	"hashedBranchLength",
	"branchNameStrict",
	"separateMajorMinor",
	"separateMultipleMajor",
	"separateMultipleMinor",
	"separateMinorPatch",
	"managerBranchPrefix",
	"multipleMajorPrs",
	"separatePatchReleases",
	"separateMajorReleases",
}

# A group of S23 keeps each pair whole: it catches all of a pair or none of
# it, kind with no matchDatasources, Envoy Gateway as docker images.
kind_whole(rule) if {
	every name in kind_pair_names {
		catches(rule, name)
	}
	not rule.matchDatasources
}

envoy_whole(rule) if {
	every name in envoy_names {
		catches(rule, name)
	}
	for_docker(rule)
}

splits(rule) if {
	catches_any(rule, kind_pair_names)
	not kind_whole(rule)
}

splits(rule) if {
	catches_any(rule, envoy_names)
	not envoy_whole(rule)
}

flux_whole(rule) if {
	every name in flux_names {
		catches(rule, name)
	}
	for_docker(rule)
}

splits(rule) if {
	catches_any(rule, flux_names)
	not flux_whole(rule)
}

group_entry(rule) if {
	group_rule(rule, kind_pair_names)
	not splits(rule)
}

group_entry(rule) if {
	group_rule(rule, envoy_names)
	not splits(rule)
}

group_entry(rule) if {
	group_rule(rule, flux_names)
	not splits(rule)
}

group_name_path(path) if {
	count(path) == 3
	path[0] == "packageRules"
	path[2] == "groupName"
	group_entry(rules[path[1]])
}

# Only the groupName of the two groups decides a branch. Any other entry can
# catch part of a pair, through a glob, a regex, matchDepNames or a criterion
# that catches() does not read; a manager or the top can name a branch after
# each package, through a template. S23 refuses the key itself, wherever it is
# written, legacy containers of packageRules included.
deny contains msg if {
	is_object(config)
	walk(config, [path, _])
	count(path) > 0
	path[count(path) - 1] in branch_keys
	not group_name_path(path)
	msg := sprintf("%s: %v sets a key that decides the branch, hence the PR, of an update; only the kind group, the Envoy group and the Flux group set one, groupName, and each catches all or none of its names, so that nothing splits kind from its node image, the charts of Envoy Gateway from its controller, or the controllers of Flux from one another", [label_pairs, path])
}

# Postgres: no other major than the one of platform.yaml.

postgres_rule_found if {
	some rule in rules
	postgres_entry(rule)
}

deny contains msg if {
	is_object(config)
	is_object(platform)
	not postgres_rule_found
	msg := sprintf("%s: no packageRules entry keeps the postgres image on allowedVersions %s, the postgres_major of platform.yaml, with matchPackageNames catching %s, no other key than %s, and only regexes or these names as patterns", [label_postgres, expected_postgres, concat(", ", postgres_names), concat(", ", guard_keys)])
}

deny contains msg if {
	some i, rule in rules
	is_object(rule)
	catches_any(rule, postgres_names)
	value := rule.allowedVersions
	value != expected_postgres
	msg := sprintf("%s: packageRules[%v] sets allowedVersions %v for the postgres image; only %s is allowed", [label_postgres, i, value, expected_postgres])
}

# kind: the node image on the minor of platform.yaml, and in one group with
# kind itself.

node_rule_found if {
	some rule in rules
	node_entry(rule)
}

deny contains msg if {
	is_object(config)
	is_object(platform)
	not node_rule_found
	msg := sprintf("%s: no packageRules entry keeps the kind node image on allowedVersions %s, the kubernetes_minor of platform.yaml, with matchPackageNames catching %s, no other key than %s, and only regexes or these names as patterns", [label_kind, expected_node, concat(", ", node_names), concat(", ", guard_keys)])
}

deny contains msg if {
	some i, rule in rules
	is_object(rule)
	catches_any(rule, node_names)
	value := rule.allowedVersions
	value != expected_node
	msg := sprintf("%s: packageRules[%v] sets allowedVersions %v for the kind node image; only %s is allowed", [label_kind, i, value, expected_node])
}

kind_group_found if {
	some rule in rules
	group_rule(rule, kind_pair_names)
	not rule.matchDatasources
}

deny contains msg if {
	is_object(config)
	not kind_group_found
	msg := sprintf("%s: no packageRules entry without matchDatasources puts %s in one groupName, with no other key than %s, and only regexes or these names as patterns, so that kind and its node image move in one PR", [label_kind, concat(", ", kind_pair_names), concat(", ", group_keys)])
}

# The cache: the patches of the line of platform.yaml, Alpine variant alone.
# A minor or a major moves by hand with cache_engine_line, when Memorystore
# serves another line by default (ADR-015, condition 16); the Debian
# variant would add 26.0 MB to the first task up (condition 9).

cache_rule_found if {
	some rule in rules
	cache_entry(rule)
}

deny contains msg if {
	is_object(config)
	is_object(platform)
	not cache_rule_found
	msg := sprintf("%s: no packageRules entry keeps the cache image on allowedVersions %s, the patches of the cache_engine_line of platform.yaml in the Alpine variant, with matchPackageNames catching %s, no other key than %s, and only regexes or these names as patterns", [label_cache, expected_cache, concat(", ", cache_names), concat(", ", guard_keys)])
}

deny contains msg if {
	some i, rule in rules
	is_object(rule)
	catches_any(rule, cache_names)
	value := rule.allowedVersions
	value != expected_cache
	msg := sprintf("%s: packageRules[%v] sets allowedVersions %v for the cache image; only %s is allowed", [label_cache, i, value, expected_cache])
}

# kubectl: the minor of platform.yaml, as for the node image. A new minor
# of kubectl goes by hand with kubernetes_minor, ADR-004 version rule.

label_kubectl := "S23 (FR-013; ADR-004, version rule, point 5)"

kubectl_rule_found if {
	some rule in rules
	kubectl_entry(rule)
}

deny contains msg if {
	is_object(config)
	is_object(platform)
	not kubectl_rule_found
	msg := sprintf("%s: no packageRules entry keeps kubectl on allowedVersions %s, the kubernetes_minor of platform.yaml, with matchPackageNames catching %s, matchDatasources github-releases or none, no other key than %s, and only regexes or these names as patterns", [label_kubectl, expected_kubectl, concat(", ", kubectl_names), concat(", ", guard_keys)])
}

deny contains msg if {
	some i, rule in rules
	is_object(rule)
	catches_any(rule, kubectl_names)
	value := rule.allowedVersions
	value != expected_kubectl
	msg := sprintf("%s: packageRules[%v] sets allowedVersions %v for kubectl; only %s is allowed", [label_kubectl, i, value, expected_kubectl])
}

# The runtime image of the API: the chiseled variant alone, a minor or a
# major moving by hand with the .NET release (ADR-018). The bare tag would
# bring back the Ubuntu image with its shell and 89 more packages.

label_api := "S23 (FR-013; ADR-018, condition 4)"

api_rule_found if {
	some rule in rules
	api_entry(rule)
}

deny contains msg if {
	is_object(config)
	not api_rule_found
	msg := sprintf("%s: no packageRules entry keeps the API runtime image on allowedVersions %s, the noble-chiseled variant alone, with matchPackageNames catching %s, no other key than %s, and only regexes or these names as patterns", [label_api, expected_api, concat(", ", api_names), concat(", ", guard_keys)])
}

deny contains msg if {
	some i, rule in rules
	is_object(rule)
	catches_any(rule, api_names)
	value := rule.allowedVersions
	value != expected_api
	msg := sprintf("%s: packageRules[%v] sets allowedVersions %v for the API runtime image; only %s is allowed", [label_api, i, value, expected_api])
}

# Betterleaks: the branch v1 (ADR-017, condition 9).

label_betterleaks := "S23 (FR-013; ADR-017, condition 9)"

betterleaks_rule_found if {
	some rule in rules
	betterleaks_entry(rule)
}

deny contains msg if {
	is_object(config)
	is_object(platform)
	not betterleaks_rule_found
	msg := sprintf("%s: no packageRules entry keeps Betterleaks on allowedVersions %s, the branch v1, with matchPackageNames catching %s, matchDatasources github-releases or none, no other key than %s, and only regexes or these names as patterns", [label_betterleaks, expected_betterleaks, concat(", ", betterleaks_names), concat(", ", guard_keys)])
}

deny contains msg if {
	some i, rule in rules
	is_object(rule)
	catches_any(rule, betterleaks_names)
	value := rule.allowedVersions
	value != expected_betterleaks
	msg := sprintf("%s: packageRules[%v] sets allowedVersions %v for Betterleaks; only %s is allowed", [label_betterleaks, i, value, expected_betterleaks])
}

# The Python package of cli/ (spec 002, T008; ADR-002, condition 2). Only CELIAN
# has one: the golden repo and the projects generated from it have none. The
# layout of CELIAN is the one where platform.yaml sits in a folder, as
# tools_prefix says. There, four entries are required and written to the
# letter, apart from their description: Copier stays below 10, Jinja2 stays at
# 3.1.6 or above, and the lock, the pyproject.toml of cli/ and the pins of the
# Python hooks of .pre-commit-config.yaml move in one group, so that the three
# places that hold the same versions change in one PR. In a project, none of
# them is accepted.
#
# Syntax read in the documentation of Renovate on 2026-12-02: allowedVersions
# takes "a version range or regex pattern" in the syntax of the versioning
# (https://docs.renovatebot.com/configuration-options/), and the pep440
# versioning takes the ranges of PEP 440 (https://docs.renovatebot.com/modules/versioning/pep440/),
# where < and >= are comparison operators (https://peps.python.org/pep-0440/).
# The depType pre-commit-python for the additional_dependencies of a hook is
# read on https://docs.renovatebot.com/modules/manager/pre-commit/ (2026-12-02);
# no run of Renovate proves it here.
label_cli := "S23 (FR-013; spec 002, T008; ADR-002, condition 2)"

copier_names := {"copier"}

jinja2_names := {"jinja2"}

expected_copier := "<10"

expected_jinja2 := ">=3.1.6"

cli_guard_keys := {"description", "matchPackageNames", "allowedVersions"}

celian_layout if {
	is_string(tools_prefix)
	tools_prefix != ""
}

cli_guard(rule, names, expected) if {
	celian_layout
	plain(rule, cli_guard_keys, names)
	every name in names {
		catches(rule, name)
	}
	rule.allowedVersions == expected
}

copier_entry(rule) if cli_guard(rule, copier_names, expected_copier)

jinja2_entry(rule) if cli_guard(rule, jinja2_names, expected_jinja2)

guard_entry(rule) if copier_entry(rule)

guard_entry(rule) if jinja2_entry(rule)

# Two dependencies of the blueprint that the Renovate of CELIAN holds on a
# branch until a person moves them by hand, in CELIAN only (a project carries
# neither entry). nginx stays on its stable branch, the even minors, in the
# alpine-slim variant of src/front/Dockerfile: BENCH-005 kept the stable
# branch (S38), and https://nginx.org/en/download.html, read on 2026-12-05,
# lists the stable 1.30.8, the mainline 1.31.10 and the legacy 1.28, 1.26 and
# 1.24 ("1.30.x stable branch", https://nginx.org/en/CHANGES-1.30). Npgsql
# stays on its major 10, as the move to .NET 11 is not decided (ADR-024).
# Each entry is optional, and written to the letter apart from its
# description. The datasource of NuGet is "nuget"
# (https://docs.renovatebot.com/modules/datasource/nuget/, read on 2026-12-05).
nginx_names := {"nginx", "library/nginx", "docker.io/library/nginx"}

expected_nginx := "/^1\\.[0-9]*[02468]\\.[0-9]+-alpine-slim$/"

npgsql_names := {"npgsql"}

expected_npgsql := "/^10\\./"

for_nuget(rule) if not rule.matchDatasources

for_nuget(rule) if "nuget" in rule.matchDatasources

nginx_entry(rule) if {
	celian_layout
	guard_rule(rule, nginx_names, expected_nginx)
}

npgsql_entry(rule) if {
	celian_layout
	plain(rule, guard_keys, npgsql_names)
	for_nuget(rule)
	every name in npgsql_names {
		catches(rule, name)
	}
	rule.allowedVersions == expected_npgsql
}

guard_entry(rule) if nginx_entry(rule)

guard_entry(rule) if npgsql_entry(rule)

cli_lock_group := {
	"matchManagers": ["pep621", "pip-compile"],
	"matchFileNames": ["apps/cli/pyproject.toml", "apps/cli/requirements.lock"],
	"groupName": "celian cli",
}

cli_hooks_group := {
	"matchManagers": ["pre-commit"],
	"matchDepTypes": ["pre-commit-python"],
	"groupName": "celian cli",
}

cli_group(rule, expected) if {
	celian_layout
	is_object(rule)
	object.remove(rule, {"description"}) == expected
}

group_entry(rule) if cli_group(rule, cli_lock_group)

group_entry(rule) if cli_group(rule, cli_hooks_group)

copier_rule_found if {
	some rule in rules
	copier_entry(rule)
}

jinja2_rule_found if {
	some rule in rules
	jinja2_entry(rule)
}

cli_lock_group_found if {
	some rule in rules
	cli_group(rule, cli_lock_group)
}

cli_hooks_group_found if {
	some rule in rules
	cli_group(rule, cli_hooks_group)
}

deny contains msg if {
	is_object(config)
	celian_layout
	not copier_rule_found
	msg := sprintf("%s: no packageRules entry keeps Copier on allowedVersions %s, the ceiling of ADR-002, condition 2, with matchPackageNames catching %s, no other key than %s, and only regexes or these names as patterns", [label_cli, expected_copier, concat(", ", copier_names), concat(", ", cli_guard_keys)])
}

deny contains msg if {
	some i, rule in rules
	is_object(rule)
	catches_any(rule, copier_names)
	value := rule.allowedVersions
	value != expected_copier
	msg := sprintf("%s: packageRules[%v] sets allowedVersions %v for Copier; only %s is allowed", [label_cli, i, value, expected_copier])
}

deny contains msg if {
	is_object(config)
	celian_layout
	not jinja2_rule_found
	msg := sprintf("%s: no packageRules entry keeps Jinja2 on allowedVersions %s, the floor of ADR-002, condition 2, with matchPackageNames catching %s, no other key than %s, and only regexes or these names as patterns", [label_cli, expected_jinja2, concat(", ", jinja2_names), concat(", ", cli_guard_keys)])
}

deny contains msg if {
	some i, rule in rules
	is_object(rule)
	catches_any(rule, jinja2_names)
	value := rule.allowedVersions
	value != expected_jinja2
	msg := sprintf("%s: packageRules[%v] sets allowedVersions %v for Jinja2; only %s is allowed", [label_cli, i, value, expected_jinja2])
}

deny contains msg if {
	is_object(config)
	celian_layout
	not cli_lock_group_found
	msg := sprintf("%s: no packageRules entry puts the lock and the pyproject.toml of cli/ in one group, to the letter apart from its description: %v", [label_cli, cli_lock_group])
}

deny contains msg if {
	is_object(config)
	celian_layout
	not cli_hooks_group_found
	msg := sprintf("%s: no packageRules entry puts the pins of the hooks in the group of cli/, to the letter apart from its description: %v", [label_cli, cli_hooks_group])
}

# Envoy Gateway: the charts and the controller image in one group.

envoy_group_found if {
	some rule in rules
	group_rule(rule, envoy_names)
	for_docker(rule)
}

deny contains msg if {
	is_object(config)
	not envoy_group_found
	msg := sprintf("%s: no packageRules entry puts the charts and the controller image of Envoy Gateway (%s) in one groupName, with no other key than %s, and only regexes or these names as patterns", [label_envoy, concat(", ", envoy_names), concat(", ", group_keys)])
}

# Task and conftest, then kind. tests/tools/install.sh and
# local/scripts/lib/preflight-checks.sh pin their versions, each under a
# "# renovate:" comment that tests/tools/check-renovate-comments.sh checks;
# kind moves with its node image, in the group above. Their custom manager
# is written once, to the letter apart from its description; its paths
# follow the one of platform.yaml, so that the renovate.json of CELIAN names
# the files under blueprints/<name>/.
tools_prefix := trim_suffix(file.path, "platform.yaml") if {
	count(platform_files) == 1
	some file in platform_files
}

escaped_prefix := replace(tools_prefix, ".", "\\.")

# In CELIAN the files that the custom managers read are the ones of the
# blueprint, blueprints/<name>/ (D15, spec 002): the folder of a layer is
# named by a Jinja condition, so is a workflow that only some targets carry,
# and a file that holds a variable ends in .jinja. A pattern then holds the
# condition with its braces escaped; the pieces are joined here so that the
# template of this file does not read them as tags. In a project, where
# tools_prefix is empty, the paths stay plain.
default blueprint_layout := false

blueprint_layout if celian_layout

layer_dir(name) := name if not blueprint_layout

layer_dir(name) := concat("", ["\\{", "% if '", name, "' in targets %\\}", name, "\\{", "% endif %\\}"]) if blueprint_layout

# The folders identity, flux and mail of the local layer exist only in the
# standard profile, so in the blueprint their name is a second condition
# (E14-3: a pattern without it matched no file).
profile_dir(name) := name if not blueprint_layout

profile_dir(name) := concat("", ["\\{", "% if profile == 'standard' %\\}", name, "\\{", "% endif %\\}"]) if blueprint_layout

jinja_suffix := "" if not blueprint_layout

jinja_suffix := "(\\.jinja)?" if blueprint_layout

workflow_suffix := concat("", ["(\\{", "% endif %\\})?(\\.jinja)?"]) if blueprint_layout

# The local layer. The blueprint holds it whatever the targets, so the
# renovate.json of CELIAN always names its files. A project holds it only when
# local is among its targets. Without it, the project has neither the
# preflight checks of that layer nor its images, and its renovate.json reads
# neither.
local_target := true

default local_layer := false

local_layer if blueprint_layout

local_layer if local_target

install_pattern := sprintf("/^%stests/tools/install\\.sh%s$/", [escaped_prefix, jinja_suffix])

preflight_pattern := sprintf("/^%s%s/scripts/lib/preflight-checks\\.sh%s$/", [escaped_prefix, layer_dir("local"), jinja_suffix])

tools_patterns := [install_pattern, preflight_pattern] if local_layer

tools_patterns := [install_pattern] if not local_layer

# The files of the tools manager and the tools they pin, as the messages
# below name them.
tools_files := sprintf("%stests/tools/install.sh and %slocal/scripts/lib/preflight-checks.sh", [tools_prefix, tools_prefix]) if local_layer

tools_files := sprintf("%stests/tools/install.sh", [tools_prefix]) if not local_layer

tools_names := "Task, conftest and kind" if local_layer

tools_names := "Task and conftest" if not local_layer

tools_manager := {
	"customType": "regex",
	"managerFilePatterns": tools_patterns,
	"matchStrings": [`# renovate: datasource=(?<datasource>github-releases) depName=(?<depName>\S+)\s+[A-Z0-9_]+_VERSION="(?<currentValue>[^"\s]+)"`],
	"extractVersionTemplate": "^v(?<version>.*)$",
	"versioningTemplate": "semver",
}

tools_manager_found if {
	some manager in object.get(config, "customManagers", [])
	is_object(manager)
	object.remove(manager, {"description"}) == tools_manager
}

# The manager of the _IMAGE variables of the workflows, written once as well,
# to the letter apart from its description. It reads the workflows of the
# project, and in CELIAN those of the golden repo too, so its patterns follow
# tools_prefix.
workflows_pattern(prefix) := sprintf("/^%s\\.github/workflows/.+\\.ya?ml$/", [replace(prefix, ".", "\\.")])

blueprint_workflows_pattern := sprintf("/^%s\\.github/workflows/.+\\.ya?ml%s$/", [escaped_prefix, workflow_suffix])

images_patterns := [workflows_pattern("")] if tools_prefix == ""

images_patterns := [workflows_pattern(""), blueprint_workflows_pattern] if tools_prefix != ""

images_manager := {
	"customType": "regex",
	"managerFilePatterns": images_patterns,
	"matchStrings": [`# renovate: datasource=(?<datasource>docker) depName=(?<depName>\S+)\s+[A-Z0-9_]+_IMAGE\s*:\s*\S+?:(?<currentValue>[^\s@]+)@(?<currentDigest>sha256:[a-f0-9]+)`],
}

# The manager of the images of the local layer, written once as well: the
# node image of local/kind/cluster.yaml, under the key image, the zot image
# of the Taskfile of the layer, under MIRROR_IMAGE, the images of the
# manifests of local/data/ and local/mail/ and the proxy image of local/platform/, under the
# key image (ADR-004, version rule, point 5; ADR-005, complement of
# 2026-11-26; ADR-011, condition 8; ADR-012, condition 5; ADR-015, condition
# 2; ADR-016). All are pinned by tag and digest, so the expression is the one
# of the _IMAGE variables, with the key image as well.
local_manager := {
	"customType": "regex",
	"managerFilePatterns": [
		sprintf("/^%s%s/kind/cluster\\.yaml%s$/", [escaped_prefix, layer_dir("local"), jinja_suffix]),
		sprintf("/^%s%s/tasks/.+\\.ya?ml%s$/", [escaped_prefix, layer_dir("local"), jinja_suffix]),
		sprintf("/^%s%s/data/.+\\.ya?ml%s$/", [escaped_prefix, layer_dir("local"), jinja_suffix]),
		sprintf("/^%s%s/%s/.+\\.ya?ml%s$/", [escaped_prefix, layer_dir("local"), profile_dir("identity"), jinja_suffix]),
		sprintf("/^%s%s/platform/.+\\.ya?ml%s$/", [escaped_prefix, layer_dir("local"), jinja_suffix]),
		sprintf("/^%s%s/%s/kustomization\\.ya?ml%s$/", [escaped_prefix, layer_dir("local"), profile_dir("flux"), jinja_suffix]),
		sprintf("/^%s%s/%s/.+\\.ya?ml%s$/", [escaped_prefix, layer_dir("local"), profile_dir("mail"), jinja_suffix]),
	],
	"matchStrings": [
		`# renovate: datasource=(?<datasource>docker) depName=(?<depName>\S+)\s+(?:image|[A-Z0-9_]+_IMAGE)\s*:\s*\S+?:(?<currentValue>[^\s@]+)@(?<currentDigest>sha256:[a-f0-9]+)`,
		# The four controllers of Flux, in the images transformer of local/flux/
		# (ADR-010, condition 6): name, tag and digest on three lines.
		`# renovate: datasource=(?<datasource>docker) depName=(?<depName>\S+)\s+- name: \S+\s+newTag: (?<currentValue>\S+)\s+digest: (?<currentDigest>sha256:[a-f0-9]+)`,
	],
}

local_manager_found if {
	some manager in object.get(config, "customManagers", [])
	is_object(manager)
	object.remove(manager, {"description"}) == local_manager
}

known_manager(manager) if {
	local_layer
	is_object(manager)
	object.remove(manager, {"description"}) == local_manager
}

# In CELIAN only (E14-3, security review of 2026-12-03): the template
# .pre-commit-config.yaml.jinja holds Jinja tags in the middle of its YAML,
# which the pre-commit manager cannot parse, so a custom manager reads each
# `rev: <SHA of 40> # frozen: <tag>` that follows a GitHub `repo:` line, and
# never `repo: local`. Its datasource is fixed, like the others, so that no
# template of the entry picks the registry.
precommit_expression := `repo: https://github\.com/(?<depName>[^/\s]+/[^/\s]+)\s+rev: (?<currentDigest>[a-f0-9]{40})\s+# frozen: (?<currentValue>\S+)`

precommit_manager := {
	"customType": "regex",
	"managerFilePatterns": [sprintf("/^%s\\.pre-commit-config\\.yaml\\.jinja$/", [escaped_prefix])],
	"matchStrings": [precommit_expression],
	"datasourceTemplate": "github-tags",
}

known_manager(manager) if {
	blueprint_layout
	is_object(manager)
	object.remove(manager, {"description"}) == precommit_manager
}

known_manager(manager) if {
	is_object(manager)
	object.remove(manager, {"description"}) == images_manager
}

known_manager(manager) if {
	is_object(manager)
	object.remove(manager, {"description"}) == tools_manager
}

# A template of an entry of customManagers wins over what its expression
# captures, and picks the datasource, the package name and the registry
# (lib/modules/manager/custom/regex/utils.ts, lines 55 to 74, Renovate
# 44.247.1), hence who dates a release. Only the known managers stay, the one
# of the local layer only with that layer.
known_managers_text := sprintf("the _IMAGE variables of the workflows, %stests/tools/install.sh with %slocal/scripts/lib/preflight-checks.sh, and the images of %slocal/kind/cluster.yaml, %slocal/tasks/, %slocal/data/, %slocal/platform/ and %slocal/mail/", [tools_prefix, tools_prefix, tools_prefix, tools_prefix, tools_prefix, tools_prefix, tools_prefix]) if local_layer

known_managers_text := sprintf("the _IMAGE variables of the workflows and %stests/tools/install.sh", [tools_prefix]) if not local_layer

deny contains msg if {
	is_object(config)
	is_string(tools_prefix)
	managers := object.get(config, "customManagers", [])
	not is_array(managers)
	msg := sprintf("%s: customManagers must be a list", [label_tools])
}

deny contains msg if {
	is_object(config)
	is_string(tools_prefix)
	managers := object.get(config, "customManagers", [])
	is_array(managers)
	some i, manager in managers
	not known_manager(manager)
	msg := sprintf("%s: customManagers[%v] is not one of the known managers, to the letter apart from the description: %s; a template of another entry picks the datasource, the package and the registry, hence who dates the release", [label_tools, i, known_managers_text])
}

deny contains msg if {
	is_object(config)
	is_string(tools_prefix)
	not tools_manager_found
	msg := sprintf("%s: no customManagers entry is the manager of %s, to the letter apart from its description (regex, github-releases, extractVersion ^v, semver); without it, Renovate never updates %s", [label_tools, tools_files, tools_names])
}

precommit_manager_found if {
	some manager in object.get(config, "customManagers", [])
	is_object(manager)
	object.remove(manager, {"description"}) == precommit_manager
}

deny contains msg if {
	is_object(config)
	is_string(tools_prefix)
	blueprint_layout
	not precommit_manager_found
	msg := sprintf("%s: no customManagers entry is the manager of %s.pre-commit-config.yaml.jinja, to the letter apart from its description (regex, github-tags, the rev with its # frozen: tag after a GitHub repo line); without it, Renovate never updates the hooks pinned in the template", [label_tools, tools_prefix])
}

# The github-actions manager reads the workflows of the blueprint whose name
# ends in a Jinja tag. A list in managerFilePatterns replaces the default one,
# so the two default patterns are kept (documentation of the manager, read on
# 2026-12-03) and the pattern of the conditional workflows is added. The pieces
# are joined so that the template does not read the braces as tags.
github_actions_patterns := [
	"/(^|/)(workflow-templates|\\.(?:github|gitea|forgejo)/(?:workflows|actions))/.+\\.ya?ml$/",
	"/(^|/)action\\.ya?ml$/",
	concat("", ["/^", escaped_prefix, "\\.github/workflows/\\{", "% if [^%]+ %\\}[\\w.-]+\\.ya?ml\\{", "% endif %\\}$/"]),
]

github_actions_found if {
	value := object.get(config, "github-actions", null)
	is_object(value)
	object.remove(value, {"description"}) == {"managerFilePatterns": github_actions_patterns}
}

deny contains msg if {
	is_object(config)
	is_string(tools_prefix)
	blueprint_layout
	not github_actions_found
	msg := sprintf("%s: github-actions must hold the default patterns of the manager and the workflows with a conditional name, and nothing else, description aside: %v; without the last one, Renovate never pins the actions of the workflows that only some targets carry", [label_tools, github_actions_patterns])
}

# config:recommended extends :ignoreModulesAndTests, whose ignorePaths hide
# tests/ from every manager (lib/config/presets/internal/default.preset.ts,
# lines 306 to 315, Renovate 44.247.1). The regex object at the top gives the
# regex managers the same list without **/tests/**, and nothing else.
regex_ignore_paths := [
	"**/node_modules/**",
	"**/bower_components/**",
	"**/vendor/**",
	"**/examples/**",
	"**/__tests__/**",
	"**/test/**",
	"**/__fixtures__/**",
]

# In CELIAN (D15, spec 002) the Renovate reads the blueprint, so golden/** is
# ignored: at the top, where the list is the one that package renovate_delay
# accepts, and in the regex object. The top list ends with
# **/policy/testdata/**, which no regex manager reads (spec 003, T041).
golden_ignore_path := "golden/**"

regex_expected_paths := regex_ignore_paths if not blueprint_layout

regex_expected_paths := array.concat(regex_ignore_paths, [golden_ignore_path]) if blueprint_layout

celian_ignore_paths := renovate_delay.celian_top_ignore_paths

top_ignore_paths_found if {
	object.get(config, "ignorePaths", null) == celian_ignore_paths
}

deny contains msg if {
	is_object(config)
	blueprint_layout
	not top_ignore_paths_found
	msg := sprintf("%s: in CELIAN, ignorePaths must hold the list of preset :ignoreModulesAndTests, then %s and the test data of the policies, nothing else: %v", [label_tools, golden_ignore_path, celian_ignore_paths])
}

regex_object_found if {
	value := object.get(config, "regex", null)
	is_object(value)
	object.remove(value, {"description"}) == {"ignorePaths": regex_expected_paths}
}

deny contains msg if {
	is_object(config)
	not regex_object_found
	msg := sprintf("%s: regex must hold ignorePaths and nothing else, description aside: %v, the list of preset :ignoreModulesAndTests without **/tests/**, so that Renovate sees tests/tools/install.sh", [label_tools, regex_expected_paths])
}

deny contains msg if {
	is_object(config)
	is_string(tools_prefix)
	local_layer
	not local_manager_found
	msg := sprintf("%s: no customManagers entry is the manager of the images of %slocal/kind/cluster.yaml, %slocal/tasks/, %slocal/data/, %slocal/platform/ and %slocal/mail/, to the letter apart from its description (regex, docker, key image or <NAME>_IMAGE, tag and digest); without it, Renovate never updates the node image of kind, the zot image and the images of the data layer", [label_kind, tools_prefix, tools_prefix, tools_prefix, tools_prefix, tools_prefix])
}

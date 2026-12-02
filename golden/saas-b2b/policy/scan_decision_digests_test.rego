# Image digests of the test data of scan_decision_test.rego, kept apart so that
# the test file can be a template without a digest (RS-02). Read by the same
# package, run by `conftest verify`: it holds no test. The digests are examples,
# not the digest of a real image.
package scan_decision

example_app := "docker.io/example/app:1.0@sha256:1111111111111111111111111111111111111111111111111111111111111111"

example_app_without_tag := "docker.io/example/app@sha256:1111111111111111111111111111111111111111111111111111111111111111"

example_app_with_a_registry_port := "registry.example.com:5000/team/app:2.0@sha256:2222222222222222222222222222222222222222222222222222222222222222"

local_tool := "docker.io/example/local-tool:3.1@sha256:3333333333333333333333333333333333333333333333333333333333333333"

local_tool_extra := "docker.io/example/local-tool-extra:1.0@sha256:4444444444444444444444444444444444444444444444444444444444444444"

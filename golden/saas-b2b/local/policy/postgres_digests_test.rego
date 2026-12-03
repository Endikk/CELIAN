# Image digests of the test data of postgres_test.rego, kept apart so that
# the test file can be a template without a digest (RS-02). Read by the same
# package, run by `conftest verify`: it holds no test.
package postgres

image := "docker.io/library/postgres:18.7-trixie@sha256:eb63372c1e05c755f55fa30cbd07aecc443676fc6c0fa90b9002d01537841e1a"

alpine_image := "docker.io/library/postgres:18.7-alpine@sha256:eb63372c1e05c755f55fa30cbd07aecc443676fc6c0fa90b9002d01537841e1a"

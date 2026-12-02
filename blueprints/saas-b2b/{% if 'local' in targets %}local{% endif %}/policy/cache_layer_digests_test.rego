# Image digests of the test data of cache_layer_test.rego, kept apart so that
# the test file can be a template without a digest (RS-02). Read by the same
# package, run by `conftest verify`: it holds no test.
package cache_layer

image := "docker.io/valkey/valkey:9.1.4-alpine@sha256:56729e68bdda139cbd3f6a2538683dc3523325fc5711ea1a379938f1b37893f0"

image_trixie := "docker.io/valkey/valkey:9.1.4-trixie@sha256:3ab0eca823ebbf0fe352476ebac330ac9e5f14b592b9a954eab296d341e81b0e"

image_older := "docker.io/valkey/valkey:9.1.3-alpine@sha256:0000000000000000000000000000000000000000000000000000000000000000"

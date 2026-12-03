# Image digests of the test data of image_digests_test.rego, kept apart so that
# the test file can be a template without a digest (RS-02). Read by the same
# package, run by `conftest verify`: it holds no test.
package image_digests

sdk := "mcr.microsoft.com/dotnet/sdk:10.0.404@sha256:bef136a371963aaa46ec97882845ef6f54dec15728bb4b128b1c2a400ffbc9b4"

runtime := "mcr.microsoft.com/dotnet/aspnet:10.0.15-noble-chiseled@sha256:bcdfe6b8e923ad3d05f01dfa805ab97c99d742823ce030856002a6db38122712"

sdk_with_a_build_argument := "mcr.microsoft.com/dotnet/sdk:${TAG}@sha256:bef136a371963aaa46ec97882845ef6f54dec15728bb4b128b1c2a400ffbc9b4"

postgres_image := "docker.io/library/postgres:18.7-trixie@sha256:eb63372c1e05c755f55fa30cbd07aecc443676fc6c0fa90b9002d01537841e1a"

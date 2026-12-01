# Stub for the red step of T162: the package exists and refuses nothing, so
# the tests and the failing cases of the bootstrap root fail cleanly. The
# rules replace this file in the next commit.
package tofu_bootstrap

deny contains msg if {
	msg := "stub"
	false
}

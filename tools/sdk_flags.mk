# Prints a variable of the Tracker CE synth plugin SDK Makefile, so SKAN is
# compiled and linked with exactly the SDK's CXXFLAGS / LDFLAGS (no copy that
# could drift). Used by the top-level Makefile:
#   make -f tools/sdk_flags.mk SDK=<path to synth-plugin-sdk> print-CXXFLAGS
include $(SDK)/Makefile

print-%:
	@echo $($*)

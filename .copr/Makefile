# Based on https://github.com/pocketblue/packages/blob/main/.copr/Makefile
spec ?= $(firstword $(wildcard *.spec))

.PHONY: srpm
srpm:
	dnf install -y rpkg rpmdevtools systemd-rpm-macros
ifneq ($(wildcard usr),)
	package="$$(rpmspec -q --srpm --qf '%{NAME}-%{VERSION}' "$(spec)")" && \
	    tar -czf "$$package.tar.gz" --transform="flags=rh;s|^|$$package/|" usr $(wildcard etc)
endif
ifeq ($(notdir $(CURDIR)),kernel-sm8550)
	install -m 0755 ../scripts/mkbootimg mkbootimg
endif
	spectool -g "$(spec)"
	rpkg srpm --outdir="$(outdir)"

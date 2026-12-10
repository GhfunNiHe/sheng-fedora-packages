#!/usr/bin/env bash
set -euo pipefail

repo_root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
cd "$repo_root"
rpmbuild_root="$HOME/rpmbuild"
spec=kernel-sm8550/kernel-sm8550.spec

export CCACHE_DIR="${CCACHE_DIR:-$HOME/.ccache}"

dnf install -y rpmdevtools dnf5-plugins git-core ccache
mkdir -p "$rpmbuild_root"/{BUILD,BUILDROOT,RPMS,SOURCES,SPECS,SRPMS,out} "$CCACHE_DIR"

spectool -g -C "$rpmbuild_root/SOURCES" "$spec"
install -m 0755 scripts/mkbootimg "$rpmbuild_root/SOURCES/"
install -m 0644 kernel-sm8550/extra-sm8550.config \
    kernel-sm8550/99-sheng-generic.conf kernel-sm8550/*.patch \
    "$rpmbuild_root/SOURCES/"

dnf builddep -y "$spec"
rpmbuild -ba --nodebuginfo --define "_topdir $rpmbuild_root" "$spec"

package_rpms=$(rpmspec -q --rpms \
    --queryformat "$rpmbuild_root/RPMS/%{ARCH}/%{NAME}-%{VERSION}-%{RELEASE}.%{ARCH}.rpm\n" \
    "$spec")
while IFS= read -r package_rpm; do
    install -m 0644 "$package_rpm" "$rpmbuild_root/out/"
done <<< "$package_rpms"
install -m 0644 "$rpmbuild_root"/BUILD/boot_*.img "$rpmbuild_root/out/"

kernel_release=$(cat "$rpmbuild_root/BUILD/kernel-version")
printf 'Kernel release: %s\n' "$kernel_release"
ls -lh "$rpmbuild_root/out/"
if [[ -n "${GITHUB_ENV:-}" ]]; then
    printf 'KREL=%s\n' "$kernel_release" >> "$GITHUB_ENV"
fi
if [[ -n "${GITHUB_STEP_SUMMARY:-}" ]]; then
    printf 'Kernel release: `%s`\n' "$kernel_release" >> "$GITHUB_STEP_SUMMARY"
fi

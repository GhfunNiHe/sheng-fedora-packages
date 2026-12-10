#!/usr/bin/env bash
set -euo pipefail

repo_root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
cd "$repo_root"
rpmbuild_root="$HOME/rpmbuild"

export CC="${CC:-ccache gcc}"
export CXX="${CXX:-ccache g++}"
export CCACHE_DIR="${CCACHE_DIR:-$HOME/.ccache}"

dnf install -y rpmdevtools dnf5-plugins systemd-rpm-macros ccache git-core
mkdir -p "$rpmbuild_root"/{BUILD,BUILDROOT,RPMS,SOURCES,SPECS,SRPMS,out} "$CCACHE_DIR"

# Build order places the local libssc before its consumers. Kernel sources
# and dependencies belong exclusively to build-kernel.sh.
packages=(
    xiaomi-sheng-firmware
    alsa-xiaomi-sheng
    xiaomi-mipps-auth
    xiaomi-charger-mode
    sheng-sensors
    sheng-fedora-configs
    libssc
    xiaomi-sheng-thp
    xiaomi-sheng-keyboard-helper
    sheng-devauth
    xiaomi-pen-status
    xiaomi-sheng-fingerprint
)

for package in "${packages[@]}"; do
    printf 'Downloading sources for %s\n' "$package"
    spectool -g -C "$rpmbuild_root/SOURCES" "$package/$package.spec"
done

for package in alsa-xiaomi-sheng sheng-sensors sheng-fedora-configs; do
    source_name=$(rpmspec -q --queryformat '%{NAME}-%{VERSION}' "$package/$package.spec")
    source_dir=$(mktemp -d)
    mkdir -p "$source_dir/$source_name"
    for directory in usr etc; do
        if [[ -d "$package/$directory" ]]; then
            cp -a "$package/$directory" "$source_dir/$source_name/"
        fi
    done
    tar -C "$source_dir" -czf "$rpmbuild_root/SOURCES/$source_name.tar.gz" "$source_name"
    rm -rf -- "$source_dir"
done

install -m 0644 sheng-sensors/adsprpcd-sensorspd.service "$rpmbuild_root/SOURCES/"
install -m 0644 libssc/wait_for_qmi_service.patch "$rpmbuild_root/SOURCES/"

for package in "${packages[@]}"; do
    spec="$package/$package.spec"
    printf '::group::Build %s\n' "$package"
    dnf builddep -y "$spec"
    rpmbuild -ba --nodebuginfo --define "_topdir $rpmbuild_root" "$spec"

    # Collect the binary packages described by this spec, excluding unrelated
    # files or old builds that may already be present under RPMS.
    package_rpms=$(rpmspec -q --rpms \
        --queryformat "$rpmbuild_root/RPMS/%{ARCH}/%{NAME}-%{VERSION}-%{RELEASE}.%{ARCH}.rpm\n" \
        "$spec")
    while IFS= read -r package_rpm; do
        install -m 0644 "$package_rpm" "$rpmbuild_root/out/"
    done <<< "$package_rpms"

    if [[ "$package" == libssc ]]; then
        # Install our patched library before dnf resolves the helper build
        # dependencies; external libssc packages do not contain this patch.
        mapfile -t libssc_rpms <<< "$package_rpms"
        dnf install -y "${libssc_rpms[@]}"
    fi
    printf '::endgroup::\n'
done

ls -lh "$rpmbuild_root/out/"

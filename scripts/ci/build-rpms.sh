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

# Discover package specs from the checkout, placing libssc before its
# consumers. Kernel sources and dependencies belong to build-kernel.sh.
shopt -s nullglob
specs=()
for spec in */*.spec; do
    case "$spec" in
        kernel-sm8550/*) continue ;;
        libssc/*) specs=("$spec" "${specs[@]}") ;;
        *) specs+=("$spec") ;;
    esac
done

for spec in "${specs[@]}"; do
    package_dir=${spec%/*}
    printf 'Downloading sources for %s\n' "$package_dir"
    spectool -g -C "$rpmbuild_root/SOURCES" "$spec"
    source_listing=$(spectool -l "$spec")
    while read -r source_label spec_source; do
        [[ "$source_label" == Source*: || "$source_label" == Patch*: ]] || continue
        if [[ "$spec_source" != *://* && -f "$package_dir/$spec_source" ]]; then
            install -m 0644 "$package_dir/$spec_source" "$rpmbuild_root/SOURCES/"
        fi
    done <<< "$source_listing"
done

for package in alsa-xiaomi-sheng sheng-sensors sheng-device-support; do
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

for spec in "${specs[@]}"; do
    printf '::group::Build %s\n' "${spec%/*}"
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

    if [[ "$spec" == libssc/* ]]; then
        # Install our patched library before dnf resolves the helper build
        # dependencies; external libssc packages do not contain this patch.
        mapfile -t libssc_rpms <<< "$package_rpms"
        dnf install -y "${libssc_rpms[@]}"
    fi

    if [[ "$spec" == libcamera/* ]]; then
        # Later specs (the PipeWire SPA plugin) must build against our
        # libcamera 0.8 with the sheng helpers, not Fedora 44/45's 0.7.2.
        libcamera_rpms=()
        while IFS= read -r rpm; do
            case ${rpm##*/} in
                libcamera-[0-9]*|libcamera-devel-[0-9]*) libcamera_rpms+=("$rpm") ;;
            esac
        done <<< "$package_rpms"
        # The container may already carry libcamera 0.7 consumers (ipa,
        # pipewire plugin); replace them with our 0.8 build.
        ((${#libcamera_rpms[@]})) && dnf install -y --allowerasing "${libcamera_rpms[@]}"
    fi
    printf '::endgroup::\n'
done

ls -lh "$rpmbuild_root/out/"

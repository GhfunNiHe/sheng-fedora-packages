%undefine        _debugsource_packages
# No debuginfo subpackage, matching the --nodebuginfo that the CI builds pass:
# Copr has no way to pass extra rpmbuild options, so the spec has to say it.
%global debug_package %{nil}
%global KERNEL_VER 7.3.4
%global KERNEL_TAG 7.3.4
%global KERNEL_RPMVER 7.3.4
%global DEVICE_NAME sheng
%global PLATFORM_NAME sm8550

Version:         %{KERNEL_RPMVER}
Release:         3.%{DEVICE_NAME}%{?dist}
ExclusiveArch:  aarch64
Name:            kernel-%{PLATFORM_NAME}
Summary:         Mainline Linux kernel for %{PLATFORM_NAME} devices (U-Boot boot)
License:         GPL-2.0-only
URL:             https://github.com/ianchb/sm8550-mainline

Source0:         %{url}/archive/%{KERNEL_TAG}.tar.gz
Source1:         https://github.com/ianchb/sm8550-mainline/releases/download/%{KERNEL_VER}/sm8550.config
Source2:         extra-sm8550.config
Patch0:          0001-media-iris-decode-order-output-and-64-capture-buffers.patch
Patch1:          0002-media-iris-deblocking-filter-controls.patch
Patch2:          0004-media-iris-preserve-timestamps-on-error-buffers.patch

BuildRequires:   bc bison dwarves diffutils elfutils-devel findutils git-core hmaccalc hostname make openssl-devel perl-interpreter rsync tar which flex bzip2 xz zstd python3 python3-devel python3-pyyaml rust rust-src bindgen rustfmt clippy opencsd-devel net-tools
BuildRequires:   clang lld llvm ccache patch

Provides:        kernel               = %{version}-%{release}
Provides:        kernel-core          = %{version}-%{release}
Provides:        kernel-modules       = %{version}-%{release}
Provides:        kernel-modules-core  = %{version}-%{release}

%description
Mainline kernel for %{PLATFORM_NAME}, packaged for the sheng device booted via
U-Boot. U-Boot's sysboot reads /extlinux/extlinux.conf off the ESP and loads
the uncompressed arm64 Image (shipped as /boot/vmlinuz-<ver>) with booti, so a
kernel update is delivered by dnf without re-flashing a boot image. Built from
source archive with commit hash resolved from the upstream tag
(e.g. %{KERNEL_VER}-%{PLATFORM_NAME}-gXXXXXXXXX).

%prep
%setup -q -n sm8550-mainline-%{KERNEL_TAG}
%patch -P0 -P1 -P2 -p1 -F0

# Resolve tag to commit hash without full clone
COMMIT_HASH=$(git ls-remote %{url}.git refs/tags/%{KERNEL_TAG} | awk '{print $1}' | cut -c1-7)
echo "Tag %{KERNEL_TAG} commit: ${COMMIT_HASH}"
LOCALVERSION_FULL="-%{PLATFORM_NAME}-g${COMMIT_HASH}"
echo "${LOCALVERSION_FULL}" > .lkv_suffix

cp %{SOURCE1} .config
sed -i '/^CONFIG_LOCALVERSION=/d' .config
sed -i 's/^CONFIG_LOCALVERSION_AUTO=y/CONFIG_LOCALVERSION_AUTO=n/' .config

# Append extra config, then normalize it with olddefconfig.
cat %{SOURCE2} >> .config

%build
LOCALVERSION_FULL=$(cat .lkv_suffix)

export CCACHE_DIR="${CCACHE_DIR:-$HOME/.ccache}"
export CCACHE_MAXSIZE="${CCACHE_MAXSIZE:-10G}"
export CCACHE_SLOPPINESS="file_macro,locale,time_macros"
export CCACHE_NOHASHDIR="true"
mkdir -p "$CCACHE_DIR"

make ARCH=arm64 CC="ccache clang" LLVM=1 LOCALVERSION="${LOCALVERSION_FULL}" olddefconfig
make ARCH=arm64 CC="ccache clang" LLVM=1 LOCALVERSION="${LOCALVERSION_FULL}" \
    -j%{?_smp_build_ncpus} Image modules dtbs

# Save the full kernel version for %%install
echo "%{KERNEL_VER}${LOCALVERSION_FULL}" > %{_topdir}/BUILD/kernel-version

%install
KERNEL_RELEASE=$(cat %{_topdir}/BUILD/kernel-version)
LOCALVERSION_FULL=$(cat .lkv_suffix)

# 1. Install modules
make ARCH=arm64 CC="ccache clang" LLVM=1 LOCALVERSION="${LOCALVERSION_FULL}" \
    INSTALL_MOD_PATH=%{buildroot} modules_install
rm -rf %{buildroot}/lib/modules/*/build
rm -rf %{buildroot}/lib/modules/*/source
# UsrMerge
mkdir -p %{buildroot}/usr
mv %{buildroot}/lib %{buildroot}/usr/

# 2. Install the kernel image to /boot. vmlinuz-<ver> is the uncompressed
#    arm64 Image that U-Boot's booti loads off the ESP (the ESP copy is made
#    in %posttrans). Nothing else in /boot is needed, so Image-*, Image.gz-*,
#    System.map-* and config-* are not shipped.
install -Dm644 arch/arm64/boot/Image %{buildroot}/boot/vmlinuz-${KERNEL_RELEASE}

# 3. Install device tree
install -Dm644 arch/arm64/boot/dts/qcom/sm8550-xiaomi-%{DEVICE_NAME}.dtb \
    %{buildroot}/boot/sm8550-xiaomi-%{DEVICE_NAME}-${KERNEL_RELEASE}.dtb
install -Dm644 arch/arm64/boot/dts/qcom/sm8550-xiaomi-%{DEVICE_NAME}.dtb \
    %{buildroot}/usr/lib/modules/${KERNEL_RELEASE}/dtb/qcom/sm8550-xiaomi-%{DEVICE_NAME}.dtb

%files
%license COPYING
/boot/sm8550-xiaomi-%{DEVICE_NAME}-*.dtb
/boot/vmlinuz-*
/usr/lib/modules/*

%posttrans
set -e

# Resolve the newly installed kernel release: the modules directory this
# package just wrote under /usr/lib/modules is the newest one.
KERNEL_RELEASE=$(ls -dt /usr/lib/modules/*/ 2>/dev/null | head -1 | sed 's#/$##; s#.*/##')
if [ -z "$KERNEL_RELEASE" ]; then
    echo "CRITICAL: no kernel modules directory found" >&2
    exit 1
fi
echo "kernel-%{PLATFORM_NAME}: configuring U-Boot boot for ${KERNEL_RELEASE}"

# 1. Module dependency database. ext4/UFS are built in, so the kernel mounts
#    root directly and no initramfs is generated (no-initramfs direct boot).
depmod -a "${KERNEL_RELEASE}"

# 2. Keep version-less copies under /boot/sheng so extlinux never has to
#    change when the kernel version changes.
mkdir -p /boot/sheng
cp -f "/boot/vmlinuz-${KERNEL_RELEASE}" /boot/sheng/vmlinuz
cp -f "/boot/sm8550-xiaomi-%{DEVICE_NAME}-${KERNEL_RELEASE}.dtb" \
    /boot/sheng/sheng.dtb
sync

# 3. extlinux.conf is written only when absent: an upgrade must never clobber
#    a boot entry the user may have hand-tuned. root= is taken verbatim from
#    the "/" entry of /etc/fstab; PARTLABEL=/UUID=/LABEL=/dev/... are all
#    valid kernel root= values, with a fallback to the established default.
if [ ! -f /boot/extlinux/extlinux.conf ]; then
    mkdir -p /boot/extlinux
    ROOT_SPEC=$(awk '!/^[[:space:]]*#/ && $2 == "/" { print $1; exit }' /etc/fstab 2>/dev/null || true)
    if [ -z "$ROOT_SPEC" ]; then
        ROOT_SPEC="PARTLABEL=linux"
        echo "kernel-%{PLATFORM_NAME}: no root entry in /etc/fstab, falling back to root=$ROOT_SPEC" >&2
    fi

    cat > /boot/extlinux/extlinux.conf <<EOF
timeout 3
default sheng

label sheng
	menu label Fedora (sheng)
	kernel ../sheng/vmlinuz
	fdt ../sheng/sheng.dtb
	append root=$ROOT_SPEC rootwait rw console=tty0 quiet systemd.gpt_auto=no cryptomgr.notests systemd.show_status=auto loglevel=3 udmabuf.size_limit_mb=256 lsm=landlock,lockdown,yama,loadpin,safesetid,ipe,selinux,bpf
EOF
    echo "kernel-%{PLATFORM_NAME}: created /boot/extlinux/extlinux.conf (root=$ROOT_SPEC)"
else
    echo "kernel-%{PLATFORM_NAME}: extlinux.conf already present, left unchanged"
fi

echo "SUCCESS: U-Boot boot files synced for ${KERNEL_RELEASE}"

%changelog
* Fri Dec 11 2026 Sheng Packaging <packaging@sheng.local> - 7.3.4-3.sheng
- Adapt phxinyang's Iris decode-order and deblocking patches to 7.3.4.
- Preserve timestamps on error buffers with Xilin Wu's Iris patch.

* Fri Dec 11 2026 Sheng Packaging <packaging@sheng.local> - 7.3.4-2.sheng
- Update to upstream 7.3.4 while retaining the U-Boot boot flow.
- Keep the Netfilter module overrides and drop the local zswap overrides.

* Sun Oct 25 2026 Sheng Packaging <packaging@sheng.local> - 7.3.0-1.sheng
- Rebase to 7.3.0
- Switch to the U-Boot boot flow: drop the Android boot.img and UEFI UKI
  generation (mkbootimg, ukify.conf, 99-sheng-generic.conf, dracut/ukify
  dependencies and the whole %pre cleanup) and sync vmlinuz + DTB to the ESP
  with an extlinux.conf that U-Boot's sysboot reads (no-initramfs direct boot)
- Ship only vmlinuz + DTB in /boot (drop the duplicate Image-*, the unused
  Image.gz-* and the debugging System.map-*/config-*)
- Keep only the current kernel on the ESP: no vmlinuz.prev fallback and no
  extra extlinux menu entry

* Sun Oct 18 2026 Sheng Packaging <packaging@sheng.local> - 7.2.6-5.sheng
- Drop the optional sheng DTS patch logic and its patch file

* Sat Oct 17 2026 Sheng Packaging <packaging@sheng.local> - 7.2.6-4.sheng
- License: GPLv2 -> GPL-2.0-only (SPDX; upstream sm8550-mainline carries the
  kernel's GPL-2.0 COPYING)
- Ship the upstream license text (%license COPYING)

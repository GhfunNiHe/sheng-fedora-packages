%undefine        _debugsource_packages
# No debuginfo subpackage, matching the --nodebuginfo that the CI builds pass:
# Copr has no way to pass extra rpmbuild options, so the spec has to say it.
%global debug_package %{nil}
%global KERNEL_VER 7.3.4
%global KERNEL_TAG 7.3.4
%global KERNEL_RPMVER 7.3.4
%global DEVICE_NAME sheng
%global PLATFORM_NAME sm8550
%global V4L2LOOPBACK_VER 0.15.4
%global KERNEL_SUFFIX -probe-fixes4

Version:         %{KERNEL_RPMVER}
Release:         15.%{DEVICE_NAME}%{?dist}
ExclusiveArch:   aarch64
Name:            kernel-%{PLATFORM_NAME}
Summary:         Mainline Linux kernel for %{PLATFORM_NAME} devices (U-Boot boot)
License:         GPL-2.0-only
URL:             https://github.com/ianchb/sm8550-mainline

Source0:         %{url}/archive/%{KERNEL_TAG}.tar.gz
Source1:         https://github.com/ianchb/sm8550-mainline/releases/download/%{KERNEL_VER}/sm8550.config
Source2:         extra-sm8550.config
Source5:         https://github.com/umlaeute/v4l2loopback/archive/refs/tags/v%{V4L2LOOPBACK_VER}.tar.gz#/v4l2loopback-%{V4L2LOOPBACK_VER}.tar.gz
# Rosemary TPIDRRO_EL0 shim; pinned to a commit, only kernel/linux is used.
Source6:         https://codeload.github.com/microlift/rosemary/tar.gz/53304e6772e63f28b171d5f0d2b52afa9ef762c3#/rosemary-53304e6.tar.gz
Patch0:          0001-media-iris-decode-order-output-and-64-capture-buffers.patch
Patch1:          0002-media-iris-deblocking-filter-controls.patch
Patch2:          0004-media-iris-preserve-timestamps-on-error-buffers.patch
Patch3:          0005-media-i2c-s5kjn1-sheng-rename-sensor-model.patch
Patch4:          0006-drm-msm-dsi-no-defer-error.patch
Patch5:          0007-asoc-cs35l43-no-defer-error.patch
Patch7:          0010-input-nvt-ts-quiet-thp-logs.patch
Patch8:          0011-arm64-dts-qcom-sm8550-fix-swr2-ports.patch
Patch9:          0012-arm64-dts-qcom-sm8550-xiaomi-sheng-dmic-rate.patch
Patch10:         0013-asoc-wcd938x-handle-impedance-failure.patch
Patch11:         0014-soc-qcom-apr-install-callback-before-probe.patch
Patch12:         0018-drm-msm-dsi-reparent-after-phy.patch
Patch13:         0019-arm64-dts-qcom-reparent-dsi-clocks-at-runtime.patch
Patch14:         0020-asoc-wcd938x-test-inject.patch
Patch15:         0021-asoc-wcd938x-test-trigger.patch
Patch16:         0015-clk-core-skip-unused-parent-powerup.patch
Patch18:         0017-clk-core-orphan-reparent.patch
Patch19:         0014b-asoc-qcom-q6apm-install-callback-when-ready.patch
Patch20:         0026-asoc-qcom-q6apm-keep-spf-wait.patch
Patch21:         0024-drm-msm-dsi-phy-clean-up-on-vco-prepare-failure.patch
Patch22:         0027-dt-bindings-display-msm-dsi-controller-allow-runtime-reparenting.patch
Patch23:         0028-clk-qcom-clk-rcg2-quiet-init-timeout.patch
Patch24:         0029-preempt-notifiers-configurable.patch

BuildRequires:   bc bison dwarves diffutils elfutils-devel findutils git-core hmaccalc hostname make openssl-devel perl-interpreter rsync tar which flex bzip2 xz zstd python3 python3-devel python3-pyyaml rust rust-src bindgen rustfmt clippy opencsd-devel net-tools
BuildRequires:   clang lld llvm ccache patch

Provides:        kernel               = %{version}-%{release}
Provides:        kernel-core          = %{version}-%{release}
Provides:        kernel-modules       = %{version}-%{release}
Provides:        kernel-modules-core  = %{version}-%{release}
Provides:        kmod(rosemary)

%description
Mainline kernel for %{PLATFORM_NAME}, packaged for the sheng device booted via
U-Boot. U-Boot's sysboot reads /boot/extlinux/extlinux.conf from the root
filesystem and loads the uncompressed arm64 Image from /boot/sheng/vmlinuz
with booti. Kernel updates are delivered by dnf without re-flashing a boot
image. Built from a source archive with the commit hash resolved from the
upstream tag (e.g. %{KERNEL_VER}-%{PLATFORM_NAME}-gXXXXXXX%{?KERNEL_SUFFIX}).

%package devel
Summary:        Development files for kernel-%{PLATFORM_NAME}
Requires:       kernel-%{PLATFORM_NAME} = %{version}-%{release}
Provides:       kernel-devel = %{version}-%{release}

%description devel
Prepared kernel build tree for building external modules (v4l2loopback and
other akmods) against this kernel.  Installed at /usr/src/kernels/<uname -r>
with the same layout as Fedora's kernel-devel.

%prep
%setup -q -n sm8550-mainline-%{KERNEL_TAG}
%patch -P0 -P1 -P2 -P3 -P4 -P5 -P7 -P8 -P9 -P10 -P11 -P12 -P13 -P14 -P15 -P16 -P18 -P19 -P20 -P21 -P22 -P23 -P24 -p1 -F0

# Unpack the out-of-tree v4l2loopback source next to the kernel tree.  Fedora
# keeps out-of-tree modules inside the kernel package (see
# sheng-fedora-packages#7), so it is built here instead of a kmod package.
tar -xzf %{SOURCE5} -C %{_builddir}

# Rosemary TPIDRRO_EL0 shim: extract only kernel/linux from the pinned
# archive, stripping rosemary-<commit>/kernel/linux/ so the three module
# sources land directly in rosemary-kmod/.
mkdir -p %{_builddir}/rosemary-kmod
tar -xzf %{SOURCE6} -C %{_builddir}/rosemary-kmod --strip-components=2 \
    --wildcards '*/kernel/linux/Makefile' '*/kernel/linux/rosemary.c' \
    '*/kernel/linux/rosemary.h'

# Resolve tag to commit hash without full clone
COMMIT_HASH=$(git ls-remote %{url}.git refs/tags/%{KERNEL_TAG} | awk '{print $1}' | cut -c1-7)
echo "Tag %{KERNEL_TAG} commit: ${COMMIT_HASH}"
LOCALVERSION_FULL="-%{PLATFORM_NAME}-g${COMMIT_HASH}%{?KERNEL_SUFFIX}"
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

# Build v4l2loopback against the kernel tree just built, with the same
# toolchain (the kernel is LLVM/Clang) and the same LOCALVERSION so the
# module vermagic matches.
make -C %{_builddir}/sm8550-mainline-%{KERNEL_TAG} \
    M=%{_builddir}/v4l2loopback-%{V4L2LOOPBACK_VER} \
    ARCH=arm64 CC="ccache clang" LLVM=1 \
    LOCALVERSION="${LOCALVERSION_FULL}" modules

# Build the Rosemary TPIDRRO_EL0 shim against the kernel tree just built,
# with the same LLVM toolchain and localversion so its vermagic matches.
make -C %{_builddir}/rosemary-kmod KDIR=%{_builddir}/sm8550-mainline-%{KERNEL_TAG} \
    ARCH=arm64 CC="ccache clang" LLVM=1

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

# 1b. Install the out-of-tree v4l2loopback module in extra/ so depmod in
#     %%posttrans indexes it together with the in-tree modules.  The kernel
#     compresses all modules, so compress this one the same way.
install -Dm644 %{_builddir}/v4l2loopback-%{V4L2LOOPBACK_VER}/v4l2loopback.ko \
    %{buildroot}/usr/lib/modules/${KERNEL_RELEASE}/extra/v4l2loopback.ko
zstd -q --rm %{buildroot}/usr/lib/modules/${KERNEL_RELEASE}/extra/v4l2loopback.ko
install -Dm644 %{_builddir}/rosemary-kmod/rosemary.ko \
    %{buildroot}/usr/lib/modules/${KERNEL_RELEASE}/extra/rosemary.ko
zstd -q --rm %{buildroot}/usr/lib/modules/${KERNEL_RELEASE}/extra/rosemary.ko

# 2. Install the uncompressed arm64 Image. %%posttrans copies it to
#    /boot/sheng/vmlinuz for U-Boot; duplicate images are not shipped.
install -Dm644 arch/arm64/boot/Image %{buildroot}/boot/vmlinuz-${KERNEL_RELEASE}

# 3. Install device tree
install -Dm644 arch/arm64/boot/dts/qcom/sm8550-xiaomi-%{DEVICE_NAME}.dtb \
    %{buildroot}/boot/sm8550-xiaomi-%{DEVICE_NAME}-${KERNEL_RELEASE}.dtb
install -Dm644 arch/arm64/boot/dts/qcom/sm8550-xiaomi-%{DEVICE_NAME}.dtb \
    %{buildroot}/usr/lib/modules/${KERNEL_RELEASE}/dtb/qcom/sm8550-xiaomi-%{DEVICE_NAME}.dtb

# External module build tree (same layout as Fedora's kernel-devel):
# akmods need the prepared headers, the built host tools and Module.symvers.
DEVELROOT=%{buildroot}%{_usrsrc}/kernels/${KERNEL_RELEASE}
mkdir -p "${DEVELROOT}"
for f in Makefile Kbuild Kconfig .config Module.symvers System.map; do
    if [ -e "$f" ]; then
        cp -a "$f" "${DEVELROOT}/"
    fi
done
mkdir -p "${DEVELROOT}/arch/arm64"
for f in arch/arm64/Makefile arch/arm64/Kbuild; do
    if [ -e "$f" ]; then
        cp -a "$f" "${DEVELROOT}/arch/arm64/"
    fi
done
cp -a arch/arm64/include "${DEVELROOT}/arch/arm64/"
cp -a include scripts "${DEVELROOT}/"

%files
%license COPYING
/boot/sm8550-xiaomi-%{DEVICE_NAME}-*.dtb
/boot/vmlinuz-*
/usr/lib/modules/*

%files devel
%{_usrsrc}/kernels/*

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
	append root=$ROOT_SPEC rootwait rw console=tty0 systemd.gpt_auto=no cryptomgr.notests systemd.show_status=auto loglevel=3 udmabuf.size_limit_mb=256
EOF
    echo "kernel-%{PLATFORM_NAME}: created /boot/extlinux/extlinux.conf (root=$ROOT_SPEC)"
else
    echo "kernel-%{PLATFORM_NAME}: extlinux.conf already present, left unchanged"
fi

echo "SUCCESS: U-Boot boot files synced for ${KERNEL_RELEASE}"

%changelog
* Mon Dec 14 2026 Yong Zhang <zy349931@163.com> - 7.3.4-62.sheng
- Refresh the upstream patch set: runtime DSI link-clock reparenting,
  q6apm/APR callback handling, clk fixes, swr2 port fixes and the final
  wcd938x impedance handling.  Drop the superseded pixel-clock and old
  q6apm patches, and use the real author name for the s5kjn1 patch.

* Sun Dec 13 2026 Sheng Packaging <packaging@sheng.local> - 7.3.4-14.sheng
- Fix the swr2 SoundWire port tables, set the VA macro DMIC sample rate,
  quiet the wcd938x impedance message, and stop logging the expected
  q6apm SPF state timeout.

* Sun Dec 13 2026 Sheng Packaging <packaging@sheng.local> - 7.3.4-13.sheng
- Log the normal THP capture/stylus mode switches with NVT_LOG instead of
  NVT_ERR, so they no longer show up as boot errors.

* Sun Dec 13 2026 Sheng Packaging <packaging@sheng.local> - 7.3.4-12.sheng
- Append -probe-fixes1 to the kernel release string via KERNEL_SUFFIX.

* Sun Dec 13 2026 Sheng Packaging <packaging@sheng.local> - 7.3.4-11.sheng
- Keep the dispcc pixel clock enabled while its RCG is reprogrammed,
  silencing the pclk "rcg didn't update its configuration" warnings.

* Sun Dec 13 2026 Sheng Packaging <packaging@sheng.local> - 7.3.4-10.sheng
- Append -probe-fixes to the kernel release so the image, device tree,
  modules and development files can coexist with earlier 7.3.4 builds.

* Sun Dec 13 2026 Sheng Packaging <packaging@sheng.local> - 7.3.4-9.sheng
- Do not park the dispcc MDP RCG at probe, silencing the spurious
  "RCG did not turn on" message at boot.

* Sun Dec 13 2026 Sheng Packaging <packaging@sheng.local> - 7.3.4-7.sheng
- Silence -EPROBE_DEFER error logs from the DSI PHY and cs35l43 until the
  two patches land in sm8550-mainline (PR #20).

* Sun Dec 13 2026 Sheng Packaging <packaging@sheng.local> - 7.3.4-6.sheng
- Merge the U-Boot rootfs extlinux boot flow with v4l2loopback, the
  kernel-devel subpackage and the sheng camera sensor patch.

* Sun Dec 13 2026 Sheng Packaging <packaging@sheng.local> - 7.3.4-5.sheng
- Build v4l2loopback against this kernel and ship it in extra/, so the
  camera bridge no longer needs an akmod or a separate kmod package.

* Fri Dec 11 2026 Sheng Packaging <packaging@sheng.local> - 7.3.4-4.sheng
- Activate SELinux through CONFIG_LSM so Fedora can relabel and enforce it.
- Publish Plymouth variants of the single-boot and dual-boot boot images.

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

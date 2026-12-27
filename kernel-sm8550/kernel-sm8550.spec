%undefine        _debugsource_packages
# No debuginfo subpackage, matching the --nodebuginfo that the CI builds pass:
# Copr has no way to pass extra rpmbuild options, so the spec has to say it.
%global debug_package %{nil}
%global KERNEL_COMMIT c6f7bf91e63f56146c4506776517186a3ae860af
%global KERNEL_SHORTCOMMIT %{sub %{KERNEL_COMMIT} 1 7}
%global DEVICE_NAME sheng
%global PLATFORM_NAME sm8550
%global KERNEL_LOCALVERSION -%{PLATFORM_NAME}-g%{KERNEL_SHORTCOMMIT}
%global V4L2LOOPBACK_VER 0.15.4

Version:         7.4.0
Release:         1.%{DEVICE_NAME}%{?dist}
ExclusiveArch:   aarch64
Name:            kernel-%{PLATFORM_NAME}
Summary:         Mainline Linux kernel for %{PLATFORM_NAME} devices (U-Boot boot)
License:         GPL-2.0-only
URL:             https://github.com/GhfunNiHe/sm8550-mainline

Source0:         %{url}/archive/%{KERNEL_COMMIT}.tar.gz#/sm8550-mainline-%{KERNEL_SHORTCOMMIT}.tar.gz
Source1:         https://github.com/ianchb/sm8550-mainline/releases/download/7.3.4/sm8550.config
Source2:         extra-sm8550.config
Source5:         https://github.com/umlaeute/v4l2loopback/archive/refs/tags/v%{V4L2LOOPBACK_VER}.tar.gz#/v4l2loopback-%{V4L2LOOPBACK_VER}.tar.gz

BuildRequires:   bc bison dwarves diffutils elfutils-devel findutils git-core hmaccalc hostname make openssl-devel perl-interpreter rsync tar which flex bzip2 xz zstd python3 python3-devel python3-pyyaml rust rust-src bindgen rustfmt clippy opencsd-devel net-tools
BuildRequires:   clang lld llvm ccache
Requires(posttrans): kmod gawk

Provides:        kernel               = %{version}-%{release}
Provides:        kernel-core          = %{version}-%{release}
Provides:        kernel-modules       = %{version}-%{release}
Provides:        kernel-modules-core  = %{version}-%{release}

%description
Mainline kernel for %{PLATFORM_NAME}, packaged for the sheng device booted via
U-Boot. U-Boot's sysboot reads /boot/extlinux/extlinux.conf from the root
filesystem and loads the uncompressed arm64 Image from /boot/sheng/vmlinuz
with booti. Kernel updates are delivered by dnf without re-flashing a boot
image. The kernel release includes the short commit ID from the sheng-7.4
branch of the SM8550 kernel repository.

%package devel
Summary:        Development files for kernel-%{PLATFORM_NAME}
Requires:       kernel-%{PLATFORM_NAME} = %{version}-%{release}
Requires:       dwarves >= 1.24
Provides:       kernel-devel = %{version}-%{release}

%description devel
Prepared kernel build tree for building external modules (v4l2loopback and
other akmods) against this kernel.  Installed at /usr/src/kernels/<uname -r>
with the same layout as Fedora's kernel-devel.

%prep
%setup -q -n sm8550-mainline-%{KERNEL_COMMIT}

# Unpack the out-of-tree v4l2loopback source next to the kernel tree.  Fedora
# keeps out-of-tree modules inside the kernel package (see
# sheng-fedora-packages#7), so it is built here instead of a kmod package.
tar -xzf %{SOURCE5} -C %{_builddir}

scripts/kconfig/merge_config.sh -m -Q %{SOURCE1} %{SOURCE2}
sed -i '/^CONFIG_LOCALVERSION=/d' .config
sed -i 's/^CONFIG_LOCALVERSION_AUTO=y/CONFIG_LOCALVERSION_AUTO=n/' .config

%build
export CCACHE_DIR="${CCACHE_DIR:-$HOME/.ccache}"
export CCACHE_MAXSIZE="${CCACHE_MAXSIZE:-10G}"
export CCACHE_SLOPPINESS="file_macro,locale,time_macros"
export CCACHE_NOHASHDIR="true"
mkdir -p "$CCACHE_DIR"

make ARCH=arm64 CC="ccache clang" LLVM=1 LOCALVERSION="%{KERNEL_LOCALVERSION}" olddefconfig
for option in LTO_NONE RUST ANDROID_BINDER_IPC_RUST DEBUG_INFO_BTF DEBUG_INFO_BTF_MODULES; do
    if ! grep -qxF "CONFIG_$option=y" .config; then
        echo "Missing required kernel option CONFIG_$option" >&2
        exit 1
    fi
done
make ARCH=arm64 CC="ccache clang" LLVM=1 LOCALVERSION="%{KERNEL_LOCALVERSION}" \
    -j%{?_smp_build_ncpus} Image modules dtbs

# Build v4l2loopback against the kernel tree just built, with the same
# toolchain (the kernel is LLVM/Clang) and the same LOCALVERSION so the
# module vermagic matches.
make -C %{_builddir}/sm8550-mainline-%{KERNEL_COMMIT} \
    M=%{_builddir}/v4l2loopback-%{V4L2LOOPBACK_VER} \
    ARCH=arm64 CC="ccache clang" LLVM=1 \
    LOCALVERSION="%{KERNEL_LOCALVERSION}" modules

# Keep the boot files, module directory and CI release identifier in sync.
test "$(cat include/config/kernel.release)" = "%{version}%{KERNEL_LOCALVERSION}"
cp include/config/kernel.release %{_topdir}/BUILD/kernel-version

%install
KERNEL_RELEASE=$(cat %{_topdir}/BUILD/kernel-version)

# 1. Install modules
make ARCH=arm64 CC="ccache clang" LLVM=1 LOCALVERSION="%{KERNEL_LOCALVERSION}" \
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
# Out-of-tree modules need the BTF resolver and base types from this kernel.
install -Dm755 tools/bpf/resolve_btfids/resolve_btfids \
    "${DEVELROOT}/tools/bpf/resolve_btfids/resolve_btfids"
llvm-objcopy --only-section=.BTF --strip-all vmlinux "${DEVELROOT}/vmlinux"
ln -s "../../../src/kernels/${KERNEL_RELEASE}" \
    "%{buildroot}/usr/lib/modules/${KERNEL_RELEASE}/build"

%files
%license COPYING
/boot/sm8550-xiaomi-%{DEVICE_NAME}-*.dtb
/boot/vmlinuz-*
/usr/lib/modules/*
%exclude /usr/lib/modules/%{version}%{KERNEL_LOCALVERSION}/build

%files devel
%{_usrsrc}/kernels/*
/usr/lib/modules/%{version}%{KERNEL_LOCALVERSION}/build

%posttrans
set -e

KERNEL_RELEASE="%{version}%{KERNEL_LOCALVERSION}"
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
#    a boot entry the user may have hand-tuned. The root entry in fstab
#    must be usable without an initramfs, e.g. PARTLABEL= or PARTUUID=.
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
* Sun Dec 27 2026 GhfunNiHe <131235947+GhfunNiHe@users.noreply.github.com> - 7.4.0-1.sheng
- Build from the sheng-7.4 commit with the device changes integrated.
- Enable Rust Binder and BTF and disable kernel LTO.
- Use the matching kernel release for U-Boot and external modules.
- Provide the build link, BTF data and resolver in the devel package.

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

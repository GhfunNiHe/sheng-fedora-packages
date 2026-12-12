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

Version:         %{KERNEL_RPMVER}
Release:         5.%{DEVICE_NAME}%{?dist}
ExclusiveArch:  aarch64
Name:            kernel-%{PLATFORM_NAME}
Summary:         Mainline Linux kernel for %{PLATFORM_NAME} devices
License:         GPL-2.0-only
URL:             https://github.com/ianchb/sm8550-mainline

Source0:         %{url}/archive/%{KERNEL_TAG}.tar.gz
Source1:         https://github.com/ianchb/sm8550-mainline/releases/download/%{KERNEL_VER}/sm8550.config
Source2:         scripts/mkbootimg
Source3:         extra-sm8550.config
Source4:         99-sheng-generic.conf
Source5:         https://github.com/umlaeute/v4l2loopback/archive/refs/tags/v%{V4L2LOOPBACK_VER}.tar.gz#/v4l2loopback-%{V4L2LOOPBACK_VER}.tar.gz
Patch0:          0001-media-iris-decode-order-output-and-64-capture-buffers.patch
Patch1:          0002-media-iris-deblocking-filter-controls.patch
Patch2:          0004-media-iris-preserve-timestamps-on-error-buffers.patch
Patch3:          0005-media-i2c-s5kjn1-sheng-rename-sensor-model.patch

BuildRequires:   bc bison dwarves diffutils elfutils-devel findutils git-core hmaccalc hostname make openssl-devel perl-interpreter rsync tar which flex bzip2 xz zstd python3 python3-devel python3-pyyaml rust rust-src bindgen rustfmt clippy opencsd-devel net-tools
BuildRequires:   clang lld llvm ccache patch

Provides:        kernel               = %{version}-%{release}
Provides:        kernel-core          = %{version}-%{release}
Provides:        kernel-modules       = %{version}-%{release}
Provides:        kernel-modules-core  = %{version}-%{release}
Requires:        dracut

%description
Mainline kernel for %{PLATFORM_NAME}, packaged for Fedora systems. Built
from a source archive with the commit hash resolved from the upstream tag
(e.g. %{KERNEL_VER}-%{PLATFORM_NAME}-gXXXXXXXXX).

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
%patch -P0 -P1 -P2 -P3 -p1 -F0

# Unpack the out-of-tree v4l2loopback source next to the kernel tree.  Fedora
# keeps out-of-tree modules inside the kernel package (see
# sheng-fedora-packages#7), so it is built here instead of a kmod package.
tar -xzf %{SOURCE5} -C %{_builddir}

# Resolve tag to commit hash without full clone
COMMIT_HASH=$(git ls-remote %{url}.git refs/tags/%{KERNEL_TAG} | awk '{print $1}' | cut -c1-7)
echo "Tag %{KERNEL_TAG} commit: ${COMMIT_HASH}"
LOCALVERSION_FULL="-%{PLATFORM_NAME}-g${COMMIT_HASH}"
echo "${LOCALVERSION_FULL}" > .lkv_suffix

cp %{SOURCE1} .config
sed -i '/^CONFIG_LOCALVERSION=/d' .config
sed -i 's/^CONFIG_LOCALVERSION_AUTO=y/CONFIG_LOCALVERSION_AUTO=n/' .config

# Append extra config, then normalize it with olddefconfig.
cat %{SOURCE3} >> .config

%build
LOCALVERSION_FULL=$(cat .lkv_suffix)

export CCACHE_DIR="${CCACHE_DIR:-$HOME/.ccache}"
export CCACHE_MAXSIZE="${CCACHE_MAXSIZE:-10G}"
export CCACHE_SLOPPINESS="file_macro,locale,time_macros"
export CCACHE_NOHASHDIR="true"
mkdir -p "$CCACHE_DIR"

make ARCH=arm64 CC="ccache clang" LLVM=1 LOCALVERSION="${LOCALVERSION_FULL}" olddefconfig
make ARCH=arm64 CC="ccache clang" LLVM=1 LOCALVERSION="${LOCALVERSION_FULL}" \
    -j%{?_smp_build_ncpus} Image Image.gz modules dtbs

# Build v4l2loopback against the kernel tree just built, with the same
# toolchain (the kernel is LLVM/Clang) and the same LOCALVERSION so the
# module vermagic matches.
make -C %{_builddir}/sm8550-mainline-%{KERNEL_TAG} \
    M=%{_builddir}/v4l2loopback-%{V4L2LOOPBACK_VER} \
    ARCH=arm64 CC="ccache clang" LLVM=1 \
    LOCALVERSION="${LOCALVERSION_FULL}" modules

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

# 2. Install kernel image, System.map, and config to /boot. These are
#    versioned so multiple kernel versions can coexist; booting happens via
#    the flashed boot.img, not these /boot files.
install -Dm644 arch/arm64/boot/Image     %{buildroot}/boot/Image-${KERNEL_RELEASE}
install -Dm644 arch/arm64/boot/Image     %{buildroot}/boot/vmlinuz-${KERNEL_RELEASE}
install -Dm644 arch/arm64/boot/Image.gz  %{buildroot}/boot/Image.gz-${KERNEL_RELEASE}
install -Dm644 System.map                %{buildroot}/boot/System.map-${KERNEL_RELEASE}
install -Dm644 .config                   %{buildroot}/boot/config-${KERNEL_RELEASE}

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

# 4. Generate boot.img (Debian-style: outside of kernel tree, image.gz + dtb first)
cat arch/arm64/boot/Image.gz \
    arch/arm64/boot/dts/qcom/sm8550-xiaomi-%{DEVICE_NAME}.dtb \
    > Image.gz-dtb_%{DEVICE_NAME}
install -Dm644 Image.gz-dtb_%{DEVICE_NAME} \
    %{buildroot}/boot/Image.gz-dtb_%{DEVICE_NAME}-${KERNEL_RELEASE}
mv Image.gz-dtb_%{DEVICE_NAME} zImage_%{DEVICE_NAME}

chmod +x %{SOURCE2}
%{SOURCE2} --kernel zImage_%{DEVICE_NAME} \
    --cmdline "root=PARTLABEL=linux rootwait rw" \
    --base 0x00000000 --kernel_offset 0x00008000 \
    --tags_offset 0x01e00000 --pagesize 4096 --id \
    -o %{_topdir}/BUILD/boot_%{DEVICE_NAME}_dualboot.img
%{SOURCE2} --kernel zImage_%{DEVICE_NAME} \
    --cmdline "root=PARTLABEL=userdata rootwait rw" \
    --base 0x00000000 --kernel_offset 0x00008000 \
    --tags_offset 0x01e00000 --pagesize 4096 --id \
    -o %{_topdir}/BUILD/boot_%{DEVICE_NAME}_singleboot.img

# Plymouth variants: same kernel and dtb, with the graphical boot cmdline.
%{SOURCE2} --kernel zImage_%{DEVICE_NAME} \
    --cmdline "root=PARTLABEL=linux rootwait rw quiet splash plymouth.ignore-serial-consoles fbcon=map:1" \
    --base 0x00000000 --kernel_offset 0x00008000 \
    --tags_offset 0x01e00000 --pagesize 4096 --id \
    -o %{_topdir}/BUILD/boot_%{DEVICE_NAME}_dualboot_plymouth.img
%{SOURCE2} --kernel zImage_%{DEVICE_NAME} \
    --cmdline "root=PARTLABEL=userdata rootwait rw quiet splash plymouth.ignore-serial-consoles fbcon=map:1" \
    --base 0x00000000 --kernel_offset 0x00008000 \
    --tags_offset 0x01e00000 --pagesize 4096 --id \
    -o %{_topdir}/BUILD/boot_%{DEVICE_NAME}_singleboot_plymouth.img

# Install the initramfs configuration consumed by %posttrans.
install -Dm644 %{SOURCE4} %{buildroot}%{_sysconfdir}/dracut.conf.d/99-sheng-generic.conf

%files
%license COPYING
/boot/Image-*
/boot/Image.gz-*
/boot/Image.gz-dtb_%{DEVICE_NAME}-*
/boot/sm8550-xiaomi-%{DEVICE_NAME}-*.dtb
/boot/vmlinuz-*
/boot/System.map-*
/boot/config-*
/usr/lib/modules/*
%config(noreplace) %{_sysconfdir}/dracut.conf.d/99-sheng-generic.conf

%files devel
%{_usrsrc}/kernels/*

%pre
# Clean up old kernel files from previous version on upgrade
if [ -f /usr/lib/modules/.kernel-version ]; then
    OLD_KVER=$(cat /usr/lib/modules/.kernel-version)
    if [ -n "$OLD_KVER" ]; then
        rm -rf "/usr/lib/modules/$OLD_KVER" 2>/dev/null || :
        rm -f "/boot/System.map-$OLD_KVER" 2>/dev/null || :
        rm -f "/boot/config-$OLD_KVER" 2>/dev/null || :
        rm -f "/boot/vmlinuz-$OLD_KVER" 2>/dev/null || :
        rm -f "/boot/initramfs-$OLD_KVER.img" 2>/dev/null || :
        rm -f "/boot/efi/EFI/fedora/fedora-$OLD_KVER.efi" 2>/dev/null || :
        rm -f "/boot/Image-$OLD_KVER" 2>/dev/null || :
        rm -f "/boot/Image.gz-$OLD_KVER" 2>/dev/null || :
        rm -f "/boot/Image.gz-dtb_%{DEVICE_NAME}-$OLD_KVER" 2>/dev/null || :
        rm -f "/boot/sm8550-xiaomi-%{DEVICE_NAME}-$OLD_KVER.dtb" 2>/dev/null || :
    fi
fi

%posttrans
set -e

# Determine the newly installed kernel version from the modules directory.
# %pre removed the previous kernel's modules, so the newest (and only) left
# is this package's own. .kernel-version is intentionally not in %files so
# multiple kernel versions do not claim the same file.
KERNEL_RELEASE=$(ls -dt /usr/lib/modules/*/ 2>/dev/null | head -1 | sed 's#/$##; s#.*/##')
if [ -z "$KERNEL_RELEASE" ]; then
    echo "CRITICAL: no kernel modules directory found" >&2
    exit 1
fi
echo "${KERNEL_RELEASE}" > /usr/lib/modules/.kernel-version

# 1. Build module dependencies for the new kernel
depmod -a "${KERNEL_RELEASE}"

INITRD_PATH="/boot/initramfs-${KERNEL_RELEASE}.img"
dracut --kver "${KERNEL_RELEASE}" --force
if [ ! -f "${INITRD_PATH}" ]; then
    echo "CRITICAL: dracut failed to generate initramfs at ${INITRD_PATH}" >&2
    exit 1
fi
echo "Initramfs generated at ${INITRD_PATH}"

%changelog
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
- Keep the Netfilter module overrides and drop the local zswap overrides.

* Fri Dec 11 2026 Sheng Packaging <packaging@sheng.local> - 7.3.4-1.sheng
- Update to upstream 7.3.4.
- Keep the standalone initramfs without assembling a UKI.

* Sun Oct 18 2026 Sheng Packaging <packaging@sheng.local> - 7.2.6-5.sheng
- Drop the optional sheng DTS patch logic and its patch file

* Sat Oct 17 2026 Sheng Packaging <packaging@sheng.local> - 7.2.6-4.sheng
- License: GPLv2 -> GPL-2.0-only (SPDX; upstream sm8550-mainline carries the
  kernel's GPL-2.0 COPYING)
- Ship the upstream license text (%license COPYING)

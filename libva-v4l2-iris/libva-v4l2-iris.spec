%global debug_package %{nil}
%global commit 0bf39a031d1860c526dd4e6523e9d5ea7180a50b
%global shortcommit %(c=%{commit}; echo ${c:0:7})
%global source_sha256 c0482df86d95dcc0475d2aac26d7b0cf9966733edc46a6c060d3cd991839fce2
%global tracked_sha256 183a9a332b54bb95d10f5ccbaad49640017beebbf5ea7ae9dc01b99361944f6f

Name:           libva-v4l2-iris
Version:        0.1.0
Release:        2.git%{shortcommit}%{?dist}
Summary:        VA-API driver for the Qualcomm Iris video decoder and encoder
License:        MIT AND LGPL-2.1-or-later
URL:            https://github.com/FFT-infra/qualcomm-iris-vaapi
Source0:        %{url}/archive/%{commit}.tar.gz#/%{name}-%{commit}.tar.gz
ExclusiveArch:  aarch64

BuildRequires:  gcc-c++ meson ninja-build binutils
BuildRequires:  pkgconfig(libva) >= 1.1.0
BuildRequires:  pkgconfig(libdrm) >= 2.4.52
BuildRequires:  pkgconfig(egl) pkgconfig(glesv2) pkgconfig(gbm)
BuildRequires:  pkgconfig(vulkan)
Requires:       v4l-utils
Recommends:     libva-utils mesa-vulkan-drivers
Provides:       qualcomm-iris-vaapi = %{version}-%{release}
Provides:       qualcomm-iris-vaapi%{?_isa} = %{version}-%{release}
Obsoletes:      qualcomm-iris-vaapi < 0.1.0-2
Obsoletes:      libva-v4l2 < 1.2
Conflicts:      qcom-va-driver

%description
VA-API backend for the Qualcomm Iris V4L2 stateful video decoder and
encoder on SM8550 devices. Installs the driver, its msm and qcom aliases,
and the upstream device diagnostics and client configuration commands.

%prep
printf '%s  %s\n' '%{source_sha256}' '%{SOURCE0}' | sha256sum -c -
%autosetup -n qualcomm-iris-vaapi-%{commit}

%build
%meson
%meson_build v4l2_drv_video

%install
DESTDIR=%{buildroot} \
IRIS_INSTALL_PREFIX=%{_prefix} \
IRIS_VA_DRIVER_DIR=%{_libdir}/dri \
IRIS_SOURCE_COMMIT=%{commit} \
IRIS_TRACKED_SOURCE_SHA256=%{tracked_sha256} \
IRIS_SOURCE_DIRTY=0 \
    sh scripts/install-system.sh %{_vpath_builddir}

# The manifest must identify the stripped payload that enters the RPM.
RPM_BUILD_ROOT=%{buildroot} %{__brp_strip} %{__strip}
RPM_BUILD_ROOT=%{buildroot} %{__brp_strip_comment_note} %{__strip} %{__objdump}
RPM_BUILD_ROOT=%{buildroot} %{__brp_strip_lto} %{__strip}
sh scripts/refresh-install-manifest.sh \
    %{buildroot}%{_datadir}/iris-vaapi/install-manifest.txt \
    %{buildroot}%{_libdir}/dri/v4l2_drv_video.so

%files
%license COPYING COPYING.LGPL COPYING.MIT
%doc README.md README.zh-CN.md AUTHORS CREDITS
%{_libdir}/dri/v4l2_drv_video.so
%{_libdir}/dri/msm_drv_video.so
%{_libdir}/dri/qcom_drv_video.so
%{_bindir}/iris-device-check
%{_bindir}/iris-verify
%{_bindir}/iris-configure-clients
%{_prefix}/lib/iris-vaapi/
%{_datadir}/iris-vaapi/

%changelog
* Fri Dec 11 2026 Sheng Packaging <packaging@sheng.local> - 0.1.0-2.git0bf39a0
- Rename the package to libva-v4l2-iris and replace qualcomm-iris-vaapi.

* Fri Dec 11 2026 Sheng Packaging <packaging@sheng.local> - 0.1.0-1.git0bf39a0
- Package phxinyang's Qualcomm Iris VA-API driver from FFT-infra's fork.
- Retain the upstream driver aliases, diagnostics and install manifest.

%global debug_package %{nil}

Name:           libssc
Version:        0.4.4
Release:        3%{?dist}
Summary:        Qualcomm Sensor Core userspace library
License:        GPL-3.0-or-later
URL:            https://codeberg.org/DylanVanAssche/libssc
Source0:        https://codeberg.org/DylanVanAssche/libssc/archive/v%{version}.tar.gz#/%{name}-%{version}.tar.gz
Patch0:         wait_for_qmi_service.patch
ExclusiveArch:  aarch64
BuildRequires:  gcc meson ninja-build
BuildRequires:  glib2-devel protobuf-c-devel protobuf-c-compiler protobuf-compiler
BuildRequires:  libqmi-devel
BuildRequires:  gobject-introspection-devel
BuildRequires:  python3-devel vala
Requires:       glib2 protobuf-c libqmi

%description
Userspace library to expose Qualcomm Sensor Core (SSC) sensors via QMI.
Provides the ssccli command-line tool for interacting with SSC sensors.

%package devel
Summary:        Development files for libssc
Requires:       %{name}%{?_isa} = %{version}-%{release}

%description devel
Headers, pkg-config metadata and Vala bindings for building against libssc.

%prep
%autosetup -p1 -n libssc

%build
%meson
%meson_build

%install
%meson_install

%files
%license LICENSE
%{_bindir}/ssccli
%{_libdir}/libssc.so.*
%exclude %{_libexecdir}/installed-tests
%exclude %{python3_sitelib}/ssc_server
%exclude %{_datadir}/gir-1.0/SSC-2.gir
%exclude %{_libdir}/girepository-1.0/SSC-2.typelib

%files devel
%{_libdir}/libssc.so
%{_includedir}/libssc
%{_libdir}/pkgconfig/libssc.pc
%{_datadir}/vala/vapi/libssc.vapi
%{_datadir}/vala/vapi/libssc.deps

%changelog
* Sun Dec 13 2026 Sheng Packaging <packaging@sheng.local> - 0.4.4-3
- Restore the local package and QMI service wait patch
- Split development files into libssc-devel for dependent builds

* Sat Oct 17 2026 Sheng Packaging <packaging@sheng.local> - 0.4.4-2
- License: GPLv3 -> GPL-3.0-or-later: upstream LICENSE is the GPL-3 text and
  the source headers grant "or any later version" (legacy GPLv3 means "only")
- Ship the upstream license text (%license LICENSE)

* Mon Oct 12 2026 Sheng Packaging <packaging@sheng.local> - 0.4.4-1
- Package Vala VAPI bindings; add vala BuildRequires so the package builds
  deterministically regardless of whether vala is present in the build env

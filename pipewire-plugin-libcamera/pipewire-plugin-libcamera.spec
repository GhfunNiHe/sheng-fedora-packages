%global debug_package %{nil}

# Fedora 44/45 build this plugin against libcamera 0.7.  The sheng images
# ship libcamera 0.8 with the sensor helpers, so the plugin has to be
# rebuilt against it.

Name:           pipewire-plugin-libcamera
Version:        1.6.12
Release:        2.sheng.1%{?dist}
Summary:        PipeWire camera plugin rebuilt for the sheng libcamera
License:        MIT
URL:            https://pipewire.org/
# The plugin is five files inside the PipeWire tree; build just those rather
# than pulling the whole media server into this repository.
Source0:        https://gitlab.freedesktop.org/pipewire/pipewire/-/archive/%{version}/pipewire-%{version}.tar.gz#/pipewire-%{version}.tar.gz
ExclusiveArch:  aarch64

BuildRequires:  gcc gcc-c++
BuildRequires:  pkgconfig(libcamera) >= 0.8
BuildRequires:  pkgconfig(libdrm)

Requires:       libcamera%{?_isa} >= 0.8
Recommends:     pipewire

%description
The PipeWire SPA plugin that exposes cameras through libcamera.  Fedora 44
and 45 build it against libcamera 0.7, which stops working as soon as the
sheng libcamera 0.8 is installed.  This package compiles the same plugin
from the PipeWire source against libcamera 0.8.

%prep
%setup -q -n pipewire-%{version}

%build
SPA_INC="-Ispa/include -Ispa/include-private"
CFLAGS="%{optflags} -fPIC -D_REENTRANT -fno-strict-aliasing -fno-strict-overflow"
LIBCAMERA_CFLAGS=$(pkg-config --cflags libcamera libdrm)

%{__cc} $CFLAGS $SPA_INC $LIBCAMERA_CFLAGS \
    -c spa/plugins/libcamera/libcamera.c -o libcamera.o
for src in libcamera-manager libcamera-device libcamera-source; do
    %{__cxx} $CFLAGS $SPA_INC $LIBCAMERA_CFLAGS \
        -c spa/plugins/libcamera/$src.cpp -o $src.o
done
%{__cxx} -shared -o libspa-libcamera.so *.o \
    $(pkg-config --libs libcamera libdrm) -lpthread

%install
install -Dm755 libspa-libcamera.so \
    %{buildroot}%{_libdir}/spa-0.2/libcamera/libspa-libcamera.so

%files
%{_libdir}/spa-0.2/libcamera/libspa-libcamera.so

%changelog
* Sun Dec 13 2026 Sheng Packaging <packaging@sheng.local> - 1.6.12-2.sheng.1
- Rebuild the SPA libcamera plugin against the sheng libcamera 0.8.0 so it
  keeps working after Fedora's 0.7-based plugin is replaced.

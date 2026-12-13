%global debug_package %{nil}
%global keyboard_version 0.2.0
%global thp_version 0.3.9
%global charger_version 0.20
%global devauth_commit bac03b5bcfefa1467ebad490edd910a6cef8a207
%global backlight_commit a79b59f0f3772b98c9208c66c5e1ac8feaa8c24d
%global camera_version 0.1.2
%global support_services sheng-wlan.service bootmac-fix-bluetooth.service sheng-suspend-tuning.service sheng-devauth.service xiaomi-charger-mode.service xiaomi-sheng-thp.service xiaomi-sheng-keyboard-helper-angle.service
%global support_units mnt-persist.mount %{support_services}

Name:           sheng-device-support
Version:        1
Release:        15%{?dist}
Summary:        Device support services and configuration for Xiaomi Pad 6S Pro
# Local configuration, charger-mode and backlight have no upstream license.
License:        Apache-2.0 AND BSD-3-Clause AND MIT AND Unknown
URL:            https://github.com/GhfunNiHe/sheng-fedora-packages
ExclusiveArch:  aarch64
Source0:        %{name}-%{version}.tar.gz
Source1:        https://github.com/ianchb/xiaomi-sheng-keyboard-helper/archive/refs/tags/v%{keyboard_version}.tar.gz#/xiaomi-sheng-keyboard-helper-v%{keyboard_version}.tar.gz
Source2:        https://github.com/ianchb/sheng_devauth/archive/%{devauth_commit}.tar.gz#/sheng_devauth-%{devauth_commit}.tar.gz
Source3:        https://github.com/ianchb/xiaomi-charger-mode/archive/refs/tags/%{charger_version}.tar.gz#/xiaomi-charger-mode-%{charger_version}.tar.gz
Source4:        https://github.com/ianchb/xiaomi-sheng-thp/archive/refs/tags/v%{thp_version}.tar.gz#/xiaomi-sheng-thp-v%{thp_version}.tar.gz
Source5:        https://github.com/slhssb/xiaomi-sheng-keyboard-backlight/archive/%{backlight_commit}.tar.gz#/xiaomi-sheng-keyboard-backlight-%{backlight_commit}.tar.gz
Source6:        https://github.com/mumuxiao722/sheng-camera/archive/refs/tags/v%{camera_version}.tar.gz#/sheng-camera-%{camera_version}.tar.gz
# https://github.com/mumuxiao722/fedora-sheng/blob/main/0001-keyboard-backlight-udev.patch
Patch0:         0001-keyboard-backlight-udev.patch
Patch1:         0002-keyboard-backlight-fedora-paths.patch
Patch2:         0003-xiaomi-sheng-thp-wait-proc.patch
Patch3:         0004-kbd-backlight-sync-skip-greeter.patch
BuildRequires:  gcc gcc-c++ make pkgconfig(glib-2.0) libssc-devel
BuildRequires:  pkgconfig(gstreamer-1.0) pkgconfig(gstreamer-app-1.0) pkgconfig(gstreamer-video-1.0)
BuildRequires:  systemd-rpm-macros
Requires:       systemd
Requires:       xiaomi-sheng-firmware
Requires:       qbootctl
Requires:       acl
Requires:       sheng-sensors
Requires:       xiaomi-sheng-fingerprint
Requires:       libssc glib2 python3 python3-gobject sudo pulseaudio-utils
Requires:       libcamera-gstreamer
Requires:       gstreamer1-plugins-base gstreamer1-plugins-good
# v4l2loopback is built into kernel-sm8550 (#7), not a separate kmod.
Requires:       kernel-sm8550 >= 7.3.4-5
Recommends:     xiaomi-mipps-auth
Provides:       sheng-fedora-configs = %{version}-%{release}
Obsoletes:      sheng-fedora-configs < 1-7
Provides:       sheng-devauth = 1.0-3
Obsoletes:      sheng-devauth < 1.0-3
Provides:       xiaomi-charger-mode = %{charger_version}-3
Obsoletes:      xiaomi-charger-mode < %{charger_version}-3
Provides:       xiaomi-sheng-thp = %{thp_version}-3
Obsoletes:      xiaomi-sheng-thp < %{thp_version}-3
Provides:       xiaomi-sheng-keyboard-helper = %{keyboard_version}-4
Obsoletes:      xiaomi-sheng-keyboard-helper < %{keyboard_version}-4

%global _firmwaredir %{_prefix}/lib/firmware

%description
System configuration, keyboard authentication, fold-angle input control,
microphone mute indication, keyboard backlight control and GNOME brightness
synchronization, charger-mode boot handling, touchscreen processing and the
libcamera to v4l2loopback camera bridge for Xiaomi Pad 6S Pro (sheng).

%prep
%setup -q -a 1 -a 2 -a 3 -a 4 -a 5 -a 6
pushd xiaomi-sheng-keyboard-backlight-%{backlight_commit}
%patch -P 0 -p1
%patch -P 1 -p1
%patch -P 3 -p1
popd
pushd xiaomi-sheng-thp-%{thp_version}
%patch -P 2 -p1
popd

%build
%make_build -C xiaomi-sheng-keyboard-helper-%{keyboard_version} CC="${CC:-gcc}"
%make_build -C sheng_devauth-%{devauth_commit} CC="${CC:-gcc}"
%make_build -C xiaomi-sheng-thp-%{thp_version} CXX="${CXX:-g++}"
%make_build -C sheng-camera-%{camera_version} CFLAGS="%{optflags}"

%install
mkdir -p %{buildroot}%{_prefix}
cp -a usr/* %{buildroot}%{_prefix}/
install -Dm755 xiaomi-sheng-keyboard-helper-%{keyboard_version}/build/xiaomi-sheng-keyboard-helper \
    %{buildroot}%{_libexecdir}/xiaomi-sheng-keyboard-helper
install -Dm644 xiaomi-sheng-keyboard-helper-%{keyboard_version}/systemd/xiaomi-sheng-keyboard-helper-angle.service \
    %{buildroot}%{_unitdir}/xiaomi-sheng-keyboard-helper-angle.service
# This unit is device-activated; give it an install target for package enablement.
printf '\n[Install]\nWantedBy=multi-user.target\n' >> \
    %{buildroot}%{_unitdir}/xiaomi-sheng-keyboard-helper-angle.service
install -Dm644 xiaomi-sheng-keyboard-helper-%{keyboard_version}/systemd-user/xiaomi-sheng-keyboard-helper-micmute.service \
    %{buildroot}%{_userunitdir}/xiaomi-sheng-keyboard-helper-micmute.service
# pactl output is localized; the helper parses its English mute status.
sed -i '/^\[Service\]/a Environment=LC_ALL=C LANG=C' \
    %{buildroot}%{_userunitdir}/xiaomi-sheng-keyboard-helper-micmute.service
install -Dm644 xiaomi-sheng-keyboard-helper-%{keyboard_version}/udev/90-xiaomi-sheng-keyboard-helper.rules \
    %{buildroot}%{_udevrulesdir}/90-xiaomi-sheng-keyboard-helper.rules
install -Dm755 sheng_devauth-%{devauth_commit}/xiaomi_devauth \
    %{buildroot}%{_bindir}/xiaomi_devauth
install -Dm755 xiaomi-charger-mode-%{charger_version}/xiaomi-charger-mode \
    %{buildroot}%{_libexecdir}/xiaomi-charger-mode
install -Dm644 xiaomi-charger-mode-%{charger_version}/xiaomi-charger-mode.service \
    %{buildroot}%{_unitdir}/xiaomi-charger-mode.service
install -Dm755 xiaomi-sheng-thp-%{thp_version}/build/xiaomi-sheng-thp \
    %{buildroot}%{_libexecdir}/xiaomi-sheng-thp/xiaomi-sheng-thp
install -Dm644 xiaomi-sheng-thp-%{thp_version}/systemd/xiaomi-sheng-thp.service \
    %{buildroot}%{_unitdir}/xiaomi-sheng-thp.service
pushd xiaomi-sheng-keyboard-backlight-%{backlight_commit}
install -Dm755 kbd-backlight %{buildroot}%{_bindir}/kbd-backlight
install -Dm755 kbd-backlight-sync %{buildroot}%{_libexecdir}/kbd-backlight-sync
install -Dm755 kbd-backlight-udev %{buildroot}%{_libexecdir}/kbd-backlight-udev
install -Dm644 kbd-backlight-sync.conf %{buildroot}%{_sysconfdir}/kbd-backlight-sync.conf
install -Dm644 kbd-backlight-sync.service %{buildroot}%{_userunitdir}/kbd-backlight-sync.service
install -Dm644 90-kbd-backlight.rules %{buildroot}%{_udevrulesdir}/90-kbd-backlight.rules
popd
# kbd-backlight-sync follows the angle helper journal with sudo; the image
# sudoers only grants password sudo, so allow these read-only commands.
install -Dm440 etc/sudoers.d/zz-sheng-backlight \
    %{buildroot}%{_sysconfdir}/sudoers.d/zz-sheng-backlight
# libcamera -> v4l2loopback bridge (source: mumuxiao722/sheng-camera).
install -Dm755 sheng-camera-%{camera_version}/sheng-camera \
    %{buildroot}%{_libexecdir}/sheng-camera
install -Dm644 sheng-camera-%{camera_version}/udev/72-sheng-camera.rules \
    %{buildroot}%{_udevrulesdir}/72-sheng-camera.rules
install -Dm644 sheng-camera-%{camera_version}/systemd/sheng-camera@.service \
    %{buildroot}%{_unitdir}/sheng-camera@.service
install -Dm644 sheng-camera-%{camera_version}/modprobe/sheng-camera.conf \
    %{buildroot}%{_prefix}/lib/modprobe.d/sheng-camera.conf
install -Dm644 sheng-camera-%{camera_version}/wireplumber/50-sheng-camera.conf \
    %{buildroot}%{_sysconfdir}/wireplumber/wireplumber.conf.d/50-sheng-camera.conf
install -Dm644 sheng-camera-%{camera_version}/README.md \
    %{buildroot}%{_docdir}/%{name}/sheng-camera-%{camera_version}/README.md
install -Dm644 sheng-camera-%{camera_version}/LICENSE \
    %{buildroot}%{_licensedir}/%{name}/sheng-camera/LICENSE
install -d -m0755 %{buildroot}%{_localstatedir}/lib/kbd-backlight
# Keep component documentation and licenses separate to preserve their names.
for component in xiaomi-sheng-keyboard-helper-%{keyboard_version} \
                 xiaomi-charger-mode-%{charger_version} \
                 xiaomi-sheng-thp-%{thp_version} \
                 xiaomi-sheng-keyboard-backlight-%{backlight_commit}; do
    install -Dm644 "$component/README.md" %{buildroot}%{_docdir}/%{name}/"$component/README.md"
done
install -Dm644 xiaomi-sheng-keyboard-helper-%{keyboard_version}/LICENSE \
    %{buildroot}%{_licensedir}/%{name}/keyboard-helper/LICENSE
install -Dm644 xiaomi-sheng-thp-%{thp_version}/LICENSE \
    %{buildroot}%{_licensedir}/%{name}/thp/LICENSE
install -Dm644 sheng_devauth-%{devauth_commit}/libs/LICENSE \
    %{buildroot}%{_licensedir}/%{name}/devauth-libs/LICENSE
# wlan_mac.bin holds the factory WLAN MAC; it lives on the read-only persist
# partition and must be visible under the firmware path when ath12k loads.
mkdir -p %{buildroot}%{_firmwaredir}/ath12k/WCN7850/hw2.0
ln -s /mnt/persist/kiwi_v2/wlan_mac.bin \
    %{buildroot}%{_firmwaredir}/ath12k/WCN7850/hw2.0/wlan_mac.bin
# Paths the DSP/sensor daemons look at; the files themselves live under
# the sheng-sensors and persist locations.
mkdir -p %{buildroot}/odm/etc/sensors %{buildroot}/mnt/vendor
ln -s /usr/share/qcom/sm8550/Xiaomi/sheng/config \
    %{buildroot}/odm/etc/sensors/config
ln -s /mnt/persist %{buildroot}/mnt/vendor/persist

%files
%{_prefix}/lib/modprobe.d/sheng-wlan.conf
%{_prefix}/lib/modules-load.d/modules.conf
%{_prefix}/lib/NetworkManager/conf.d/99-sheng-wifi-mac-addr.conf
%{_prefix}/lib/sysctl.d/99-quiet-console.conf
%{_unitdir}/mnt-persist.mount
%{_unitdir}/sheng-wlan.service
%{_unitdir}/bootmac-fix-bluetooth.service
%{_unitdir}/sheng-suspend-tuning.service
%{_unitdir}/getty@tty1.service.d/autologin.conf
%{_unitdir}/rmtfs.service.d/10-sheng-no-rproc-sync.conf
%{_unitdir}/waydroid-container.service.d/99-clean-stop.conf
%{_prefix}/lib/tmpfiles.d/99-sheng-x11-unix.conf
%{_prefix}/lib/systemd/system-shutdown/f2fs-root-shutdown
# sta, the Android desktop entry and the icon moved to the dedicated
# "switch-android" package.
%{_libexecdir}/bootmac-fix
%{_libexecdir}/sheng-suspend-tuning
%{_firmwaredir}/ath12k/WCN7850/hw2.0/wlan_mac.bin
/odm/etc/sensors/config
/mnt/vendor/persist

%{_bindir}/xiaomi_devauth
%{_bindir}/kbd-backlight
%{_libexecdir}/xiaomi-sheng-keyboard-helper
%{_libexecdir}/xiaomi-charger-mode
%{_libexecdir}/xiaomi-sheng-thp
%{_libexecdir}/kbd-backlight-sync
%{_libexecdir}/kbd-backlight-udev
%{_unitdir}/sheng-devauth.service
%dir %{_unitdir}/sheng-devauth.service.d
%config(noreplace) %{_unitdir}/sheng-devauth.service.d/qtee.conf
%{_unitdir}/xiaomi-charger-mode.service
%{_unitdir}/xiaomi-sheng-thp.service
%{_unitdir}/xiaomi-sheng-keyboard-helper-angle.service
%{_userunitdir}/xiaomi-sheng-keyboard-helper-micmute.service
%{_userunitdir}/kbd-backlight-sync.service
%{_udevrulesdir}/90-xiaomi-sheng-keyboard-helper.rules
%{_udevrulesdir}/90-kbd-backlight.rules
%{_udevrulesdir}/90-sheng-internal-storage.rules
%{_libexecdir}/sheng-camera
%{_udevrulesdir}/72-sheng-camera.rules
%{_unitdir}/sheng-camera@.service
%{_prefix}/lib/modprobe.d/sheng-camera.conf
%{_sysconfdir}/wireplumber/wireplumber.conf.d/50-sheng-camera.conf
%config(noreplace) %{_sysconfdir}/kbd-backlight-sync.conf
%attr(0440,root,root) %{_sysconfdir}/sudoers.d/zz-sheng-backlight
%dir %{_localstatedir}/lib/kbd-backlight
%ghost %{_localstatedir}/lib/kbd-backlight/brightness
%doc %{_docdir}/%{name}
%license %{_licensedir}/%{name}

%pre
# Obsoleted packages stop their units in %%preun. Keep their running state
# only until %%posttrans, when all old package scriptlets have finished.
if [ -d /run/systemd/system ]; then
    install -d -m0700 /run/%{name}
    : > /run/%{name}/restart-units
    for unit in %{support_units}; do
        if systemctl is-active --quiet "$unit"; then
            echo "$unit" >> /run/%{name}/restart-units
        fi
    done
fi

%post
# Preserve the last manually installed backlight value on the first RPM install.
if [ ! -e %{_localstatedir}/lib/kbd-backlight/brightness ] && [ -r /etc/kbd-backlight ]; then
    value=$(cat /etc/kbd-backlight)
    case "$value" in
        ''|*[!0-9]*) ;;
        *) if [ "$value" -le 100 ] 2>/dev/null; then
               echo "$value" > %{_localstatedir}/lib/kbd-backlight/brightness
           fi ;;
    esac
fi
%systemd_post %{support_units}
%systemd_user_post kbd-backlight-sync.service
# Apply the internal-storage rule to partitions udev enumerated earlier.
if command -v udevadm >/dev/null 2>&1; then
    udevadm control --reload || :
    udevadm trigger --subsystem-match=block --action=change || :
fi

%preun
%systemd_preun %{support_units}
%systemd_user_preun kbd-backlight-sync.service

%postun
%systemd_postun_with_restart %{support_services}
%systemd_user_postun_with_restart kbd-backlight-sync.service xiaomi-sheng-keyboard-helper-micmute.service
if command -v udevadm >/dev/null 2>&1; then
    udevadm control --reload || :
fi

%posttrans
# Enable after old package removal, which may have disabled shared unit names.
systemctl enable %{support_units} || :
systemctl --global enable kbd-backlight-sync.service || :
if [ -r /run/%{name}/restart-units ]; then
    while IFS= read -r unit; do
        systemctl --no-block start "$unit" || :
    done < /run/%{name}/restart-units
    rm -f /run/%{name}/restart-units
    rmdir /run/%{name} 2>/dev/null || :
fi
if command -v udevadm >/dev/null 2>&1; then
    udevadm control --reload || :
fi

%changelog
* Sun Dec 13 2026 Sheng Packaging <packaging@sheng.local> - 1-15
- Drop sheng-audio-init: the kernel now initializes the dispcc/codec path
  correctly, and audio works without forcing the MultiMedia1 volume at boot.

* Sun Dec 13 2026 Sheng Packaging <packaging@sheng.local> - 1-14
- Do not start kbd-backlight-sync for the GDM greeter: it ran sudo there and
  produced a pam_succeed_if error for the greeter's dynamic uid.

* Sun Dec 13 2026 Sheng Packaging <packaging@sheng.local> - 1-13
- Wait for the nvt_thp proc nodes before starting xiaomi-sheng-thp, so a
  fast boot does not log a failed unit before the automatic restart
  (carries xiaomi-sheng-thp PR #3 until a new tag is released).

* Sun Dec 13 2026 Sheng Packaging <packaging@sheng.local> - 1-12
- Build the consolidated device helpers against libssc-devel from Terra.

* Sun Dec 13 2026 Sheng Packaging <packaging@sheng.local> - 1-11
- Allow the session to read the fold-angle helper journal: kbd-backlight-sync
  calls sudo journalctl, which failed every few seconds because the image
  sudoers only grants password authentication.

* Sun Dec 13 2026 Sheng Packaging <packaging@sheng.local> - 1-10
- Integrate the sheng-camera libcamera to v4l2loopback bridge, which
  replaces the standalone sheng-camera package (sheng-fedora-packages#13).
- Require kernel-sm8550 >= 7.3.4-5 for the in-kernel v4l2loopback module.

* Sun Dec 13 2026 Sheng Packaging <packaging@sheng.local> - 1-9
- Hide non-Linux partitions on the internal UFS from udisks clients such as
  GNOME Files and Shell.
- Drop the qbootctl wait-for-partitions drop-in; qbootctl orders the boot
  partition devices itself.

* Sat Dec 12 2026 Sheng Packaging <packaging@sheng.local> - 1-8
- Preserve upstream sudo calls and enable the backlight sync user service.

* Sat Dec 12 2026 Sheng Packaging <packaging@sheng.local> - 1-7
- Rename sheng-fedora-configs to sheng-device-support.
- Merge keyboard helper, devauth, charger mode and THP into one device package.
- Add keyboard backlight control with the fedora-sheng udev restore patch.
- Use Fedora paths and preserve services when replacing the old packages.

* Sat Dec 12 2026 mumuxiao722 <zy349931@163.com> - 1-6
- Require acl: 60-fastrpc.rules uses /bin/setfacl on /dev/dma_heap/system;
  without it the DSP daemons fail with out of memory.
- Link /odm/etc/sensors/config to the sheng-sensors config directory and
  /mnt/vendor/persist to /mnt/persist, the paths the daemons expect.

* Thu Dec 10 2026 mumuxiao722 <zy349931@163.com> - 1-5
- Require alsa-utils: sheng-audio-init is skipped without amixer.
- sheng-wlan.service: make the persist MAC check best effort, so a unit
  with an empty /mnt/persist/kiwi_v2 still loads ath12k_wifi7 (ath12k
  falls back to a random MAC) instead of having no WiFi at all.

* Mon Oct 19 2026 Sheng Packaging <packaging@sheng.local> - 1-4
- Ship a qbootctl drop-in that orders qbootctl.service after the boot_a and
  boot_b udev device units, and require qbootctl so ABL sees the Linux slot
  marked successful.

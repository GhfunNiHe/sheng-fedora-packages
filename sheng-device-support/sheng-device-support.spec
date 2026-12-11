%global debug_package %{nil}

Name:           sheng-device-support
Version:        1
Release:        6%{?dist}
Summary:        System configuration and helper scripts for Xiaomi Pad 6S Pro (sheng)
License:        Unknown
URL:            https://github.com/runesign/mipad-6s-pro-linux
BuildArch:      noarch
Source0:        %{name}-%{version}.tar.gz
BuildRequires:  systemd-rpm-macros
Requires:       systemd
Requires:       xiaomi-sheng-firmware
Requires:       qbootctl
Requires:       alsa-utils
Provides:       sheng-fedora-configs = %{version}-%{release}
Obsoletes:      sheng-fedora-configs < 1-6

%global _firmwaredir %{_prefix}/lib/firmware
%global device_support_units mnt-persist.mount sheng-wlan.service bootmac-fix-bluetooth.service sheng-audio-init.service sheng-suspend-tuning.service
%global device_support_state /run/rpm-state/%{name}

%description
Device support configuration and helper scripts for Xiaomi Pad 6S Pro
(sheng), including boot, audio, network, and power management setup.

%prep
%autosetup

%build
# Nothing to build

%install
mkdir -p %{buildroot}%{_prefix}
cp -a usr/* %{buildroot}%{_prefix}/
# wlan_mac.bin holds the factory WLAN MAC; it lives on the read-only persist
# partition and must be visible under the firmware path when ath12k loads.
mkdir -p %{buildroot}%{_firmwaredir}/ath12k/WCN7850/hw2.0
ln -s /mnt/persist/kiwi_v2/wlan_mac.bin \
    %{buildroot}%{_firmwaredir}/ath12k/WCN7850/hw2.0/wlan_mac.bin

%files
%{_prefix}/lib/modprobe.d/sheng-wlan.conf
%{_prefix}/lib/modules-load.d/modules.conf
%{_prefix}/lib/NetworkManager/conf.d/99-sheng-wifi-mac-addr.conf
%{_prefix}/lib/sysctl.d/99-quiet-console.conf
%{_unitdir}/mnt-persist.mount
%{_unitdir}/sheng-wlan.service
%{_unitdir}/bootmac-fix-bluetooth.service
%{_unitdir}/sheng-audio-init.service
%{_unitdir}/sheng-suspend-tuning.service
%{_unitdir}/getty@tty1.service.d/autologin.conf
# ABL drains the slot retry counter unless qbootctl marks the Linux boot
# successful; wait for udev to create both boot partition symlinks first.
%{_unitdir}/qbootctl.service.d/wait-for-partitions.conf
%{_unitdir}/rmtfs.service.d/10-sheng-no-rproc-sync.conf
%{_unitdir}/waydroid-container.service.d/99-clean-stop.conf
%{_prefix}/lib/tmpfiles.d/99-sheng-x11-unix.conf
%{_prefix}/lib/systemd/system-shutdown/f2fs-root-shutdown
# sta, the Android desktop entry and the icon moved to the dedicated
# "switch-android" package.
%{_libexecdir}/bootmac-fix
%{_libexecdir}/sheng-audio-init
%{_libexecdir}/sheng-suspend-tuning
%{_firmwaredir}/ath12k/WCN7850/hw2.0/wlan_mac.bin

%pre
rm -f %{device_support_state}/active-units

%post
%systemd_post %{device_support_units}

%preun
%systemd_preun %{device_support_units}

%postun
%systemd_postun_with_restart sheng-wlan.service bootmac-fix-bluetooth.service sheng-audio-init.service sheng-suspend-tuning.service

%triggerun -- sheng-fedora-configs < 1-6
if [ -d /run/systemd/system ]; then
    mkdir -p %{device_support_state}
    for unit in %{device_support_units}; do
        if systemctl is-active --quiet "$unit"; then
            printf '%%s\n' "$unit"
        fi
    done > %{device_support_state}/active-units
fi

%posttrans
systemctl enable %{device_support_units} || :
if [ -f %{device_support_state}/active-units ]; then
    while IFS= read -r unit; do
        systemctl start "$unit" || :
    done < %{device_support_state}/active-units
    rm -f %{device_support_state}/active-units
    rmdir %{device_support_state} || :
fi

%changelog
* Sat Dec 12 2026 Sheng Packaging <packaging@sheng.local> - 1-6
- Rename sheng-fedora-configs to sheng-device-support and replace the old
  package on upgrade.

* Thu Dec 10 2026 mumuxiao722 <zy349931@163.com> - 1-5
- Require alsa-utils: sheng-audio-init is skipped without amixer.
- sheng-wlan.service: make the persist MAC check best effort, so a unit
  with an empty /mnt/persist/kiwi_v2 still loads ath12k_wifi7 (ath12k
  falls back to a random MAC) instead of having no WiFi at all.

* Mon Oct 19 2026 Sheng Packaging <packaging@sheng.local> - 1-4
- Ship a qbootctl drop-in that orders qbootctl.service after the boot_a and
  boot_b udev device units, and require qbootctl so ABL sees the Linux slot
  marked successful.

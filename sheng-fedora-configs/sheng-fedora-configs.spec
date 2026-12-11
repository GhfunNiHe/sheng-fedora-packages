%global debug_package %{nil}

Name:           sheng-fedora-configs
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
Requires:       acl
Requires:       sheng-sensors

%global _firmwaredir %{_prefix}/lib/firmware

%description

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
/odm/etc/sensors/config
/mnt/vendor/persist

%post
%systemd_post mnt-persist.mount sheng-wlan.service bootmac-fix-bluetooth.service sheng-audio-init.service sheng-suspend-tuning.service
systemctl enable mnt-persist.mount sheng-wlan.service bootmac-fix-bluetooth.service sheng-audio-init.service sheng-suspend-tuning.service || :

%preun
%systemd_preun mnt-persist.mount sheng-wlan.service bootmac-fix-bluetooth.service sheng-audio-init.service sheng-suspend-tuning.service

%postun
%systemd_postun_with_restart sheng-wlan.service bootmac-fix-bluetooth.service sheng-audio-init.service sheng-suspend-tuning.service

%changelog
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

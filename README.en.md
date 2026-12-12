### [中文版](README.md)

## Build and Download

| Fedora | Regular RPM Workflow | Kernel Workflow |
| --- | --- | --- |
| 44 | [fedora-44.yml](.github/workflows/fedora-44.yml) | [fedora-44-kernel.yml](.github/workflows/fedora-44-kernel.yml) |
| 45 | [fedora-45.yml](.github/workflows/fedora-45.yml) | [fedora-45-kernel.yml](.github/workflows/fedora-45-kernel.yml) |
| Rawhide | [fedora-rawhide.yml](.github/workflows/fedora-rawhide.yml) | [fedora-rawhide-kernel.yml](.github/workflows/fedora-rawhide-kernel.yml) |

Each download entry is created after the first successful release for that version and is updated continuously thereafter. Regular package builds update the device support and kernel package RPMs, recording their respective source commits and build links. The three tags move forward with each successful release instead of creating a new Release on every build.

SRPMs can be downloaded from the `source packages` artifact of the corresponding Actions run. When triggered manually, releases are only published if `main` is selected; other branches only run builds. Failed builds retain the build cache for retries.

`sheng-device-support` merges and replaces `sheng-fedora-configs`, `sheng-devauth`, `xiaomi-sheng-keyboard-helper`, `xiaomi-charger-mode`, and `xiaomi-sheng-thp`. These components are no longer packaged separately.

Fedora Copr: [a0d8c926/sheng-fedora-packages](https://copr.fedorainfracloud.org/coprs/a0d8c926/sheng-fedora-packages/)

How to enable:
```bash
sudo dnf copr enable a0d8c926/sheng-fedora-packages

```

## Sensor Proxy: Using Pocketblue's `iio-sensor-proxy`

This repository no longer packages `iio-sensor-proxy-ssc`, switching instead to `iio-sensor-proxy` provided by [pocketblue/common](https://copr.fedorainfracloud.org/coprs/pocketblue/common/package/iio-sensor-proxy/). This package has Qualcomm Sensor Core (SSC) support enabled; the official Fedora package of the same name does not enable SSC and cannot be used to access the SSC sensors on this device.

Enable the COPR repository and exclude the package of the same name from the official Fedora repositories so that future upgrades do not replace it with the non-SSC build. The following commands apply to DNF5 on Fedora 44/45; if you already have an `excludepkgs` configuration, keep your existing list and append `iio-sensor-proxy`. If `updates-testing` is enabled, apply the same exclusion rule to it as well.

```bash
sudo dnf install dnf5-plugins
sudo dnf copr enable pocketblue/common
sudo dnf config-manager setopt 'fedora.excludepkgs=iio-sensor-proxy' 'updates.excludepkgs=iio-sensor-proxy'

```

Install `libssc` and `sheng-sensors` from this repository's Releases, then install the proxy:

```bash
sudo dnf install ./libssc-*.aarch64.rpm ./sheng-sensors-*.noarch.rpm
sudo dnf install iio-sensor-proxy

```

If you already have the old `iio-sensor-proxy-ssc` installed, replace the last command above with a single-transaction swap to avoid removing packages that depend on it:

```bash
sudo dnf swap iio-sensor-proxy-ssc iio-sensor-proxy

```

If you already have the official Fedora package of the same name installed, run the following command to switch to the Pocketblue build (a downgrade may be required):

```bash
sudo dnf distro-sync iio-sensor-proxy

```

After installation, restart the proxy service and verify the sensors:

```bash
sudo systemctl restart iio-sensor-proxy.service
monitor-sensor

```

The polkit permission rules granting the `wheel` group access to sensors are provided by `sheng-sensors`. `libssc` is still built by this repository and includes the wait-and-retry logic from `wait_for_qmi_service.patch`.

```

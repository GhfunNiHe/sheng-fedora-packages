## ⚠️警告
由于项目所有者换设备出了，在 `7f8b488` 的提交后的更改可能得不到测试验证，请自行测试，有问题请在 [issues](https://github.com/GhfunNiHe/sheng-fedora-packages/issues) 提出

## 传感器代理：使用 Pocketblue 的 iio-sensor-proxy

本仓库不再打包 `iio-sensor-proxy-ssc`，改用 [pocketblue/common](https://copr.fedorainfracloud.org/coprs/pocketblue/common/package/iio-sensor-proxy/) 提供的 `iio-sensor-proxy`。该包启用了 Qualcomm Sensor Core（SSC）支持；Fedora 官方同名包未启用 SSC，不能用于访问本设备的 SSC 传感器。

启用 COPR，并在 Fedora 官方仓库中排除这个同名包，避免后续升级换回不带 SSC 的版本。以下命令适用于 Fedora 44/45 的 DNF5；如果已有 `excludepkgs` 配置，先保留原列表，再追加 `iio-sensor-proxy`。启用了 `updates-testing` 时，也要对它设置相同排除规则。

```bash
sudo dnf install dnf5-plugins
sudo dnf copr enable pocketblue/common
sudo dnf config-manager setopt 'fedora.excludepkgs=iio-sensor-proxy' 'updates.excludepkgs=iio-sensor-proxy'
```

安装本仓库 Release 中的 `libssc` 和 `sheng-sensors`，再安装代理：

```bash
sudo dnf install ./libssc-*.aarch64.rpm ./sheng-sensors-*.noarch.rpm
sudo dnf install iio-sensor-proxy
```

如果已经安装旧的 `iio-sensor-proxy-ssc`，将上面的最后一条命令改为单次事务替换，避免删除依赖它的软件：

```bash
sudo dnf swap iio-sensor-proxy-ssc iio-sensor-proxy
```

如果已安装 Fedora 官方的同名包，则用下面的命令切换到 Pocketblue 版本（可能需要降级）：

```bash
sudo dnf distro-sync iio-sensor-proxy
```

安装后重新启动代理并检查传感器：

```bash
sudo systemctl restart iio-sensor-proxy.service
monitor-sensor
```

`wheel` 组访问传感器的 polkit 权限规则由 `sheng-sensors` 提供。`libssc` 仍由本仓库构建，包含 `wait_for_qmi_service.patch` 的等待重试逻辑。

## ⚠️警告
由于项目所有者换设备出了，在 `7f8b488` 的提交后的更改可能得不到测试验证，请自行测试，有问题请在 [issues](https://github.com/GhfunNiHe/sheng-fedora-packages/issues) 提出

## 构建和下载

COPR 工作流构建全部包，覆盖 Fedora 44、45、Rawhide 的 aarch64；支持手动运行，合并到 `main` 后，相关包和构建配置的推送也会触发。创建项目和配置凭据的方法见 [COPR 构建说明](.copr/README.md)。

GitHub Release 构建中，普通 RPM 和内核分别构建，各 Fedora 版本使用对应的容器。工作流支持手动运行，`main` 上相关文件变更也会自动触发；PR 运行构建检查，合并后才发布产物。

| Fedora | 普通 RPM 工作流 | 内核工作流 | 下载入口 |
| --- | --- | --- | --- |
| 44 | [fedora-44.yml](.github/workflows/fedora-44.yml) | [fedora-44-kernel.yml](.github/workflows/fedora-44-kernel.yml) | [fedora-44-rpm](https://github.com/GhfunNiHe/sheng-fedora-packages/releases/tag/fedora-44-rpm) |
| 45 | [fedora-45.yml](.github/workflows/fedora-45.yml) | [fedora-45-kernel.yml](.github/workflows/fedora-45-kernel.yml) | [fedora-45-rpm](https://github.com/GhfunNiHe/sheng-fedora-packages/releases/tag/fedora-45-rpm) |
| Rawhide | [fedora-rawhide.yml](.github/workflows/fedora-rawhide.yml) | [fedora-rawhide-kernel.yml](.github/workflows/fedora-rawhide-kernel.yml) | [fedora-rawhide-rpm](https://github.com/GhfunNiHe/sheng-fedora-packages/releases/tag/fedora-rawhide-rpm) |

每个下载入口在该版本首次成功发布后创建，之后持续更新。普通包构建更新设备支持 RPM；内核构建更新 `kernel-sm8550` RPM 和 `boot_sheng_dualboot.img`、`boot_sheng_singleboot.img`。两类产物共用同一个 Release，各自替换旧文件，并分别记录源码提交和构建链接。三个标签随成功发布前移，不再按每次构建创建新 Release

SRPM 可从对应 Actions 运行的 source packages artifact 下载。手动运行时选择 `main` 才会发布，其他分支只构建；失败构建保留编译缓存供重试使用。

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

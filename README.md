## ⚠️警告

由于项目所有者换设备出了，在 `7f8b488` 的提交后的更改可能得不到测试验证，请自行测试，有问题请在 [issues](https://github.com/GhfunNiHe/sheng-fedora-packages/issues) 提出

## 构建和下载

`u-boot` 分支保留 U-Boot 的 extlinux 启动流程，内核更新为 7.3.4。普通 RPM 和内核分别构建，相关文件的推送和 PR 会自动触发；也可手动运行工作流并选择 `u-boot` 分支。

| Fedora | 普通 RPM 工作流 | 内核工作流 |
| --- | --- | --- |
| 44 | [fedora-44.yml](.github/workflows/fedora-44.yml) | [fedora-44-kernel.yml](.github/workflows/fedora-44-kernel.yml) |
| 45 | [fedora-45.yml](.github/workflows/fedora-45.yml) | [fedora-45-kernel.yml](.github/workflows/fedora-45-kernel.yml) |
| Rawhide | [fedora-rawhide.yml](.github/workflows/fedora-rawhide.yml) | [fedora-rawhide-kernel.yml](.github/workflows/fedora-rawhide-kernel.yml) |

从 Actions 运行的 artifacts 下载 RPM 和 SRPM。此分支的内核产物是 `kernel-sm8550` RPM；安装后由包脚本把内核和 DTB 同步到 ESP，供 U-Boot 加载。仓库的三个动态 Release 对应 `main` 构建。

## 依赖：libssc 来自 Terra 或 pocketblue/common，iio-sensor-proxy 来自 pocketblue/common

本仓库不再打包 `libssc` 和 `iio-sensor-proxy`：

- `libssc` 由 [Terra](https://terra.fyralabs.com) 或 pocketblue/common 提供，两者都含 `libssc` 与 `libssc-devel`。pocketblue 的最新构建是 0.4.4，但 `fedora-45-aarch64` 仓库目前仍是 0.4.1（0.4.4 的构建没有包含 f45 chroot）；Terra 是 0.4.4。两者 ABI 相同（`libssc.so.2` / `LIBSSC_0.4.0`），`xiaomi-sheng-thp`、`xiaomi-sheng-keyboard-helper` 构建和运行都依赖它，满足 `libssc.so.2` 即可。
- `iio-sensor-proxy` 由 [pocketblue/common](https://copr.fedorainfracloud.org/coprs/pocketblue/common/) 提供（SSC-enabled 的 3.9-1）。Fedora 官方源也有同名包 3.9-3，但它不带 SSC 支持；必须让 pocketblue 的包优先，否则装到的代理看不到传感器。

### 安装 iio-sensor-proxy（只排除 Fedora 官方的同名包）

DNF 没有“单个包优先级”，`priority` 只能按仓库设置。但可以在 Fedora 官方源上做包级 `exclude`，只把 Fedora 的 `iio-sensor-proxy` 隐藏掉；pocketblue/common 的其他包不受影响，也不需要给 pocketblue 整个仓库设 priority。

```bash
sudo dnf copr enable pocketblue/common
sudo dnf config-manager setopt 'fedora.excludepkgs=iio-sensor-proxy' 'updates.excludepkgs=iio-sensor-proxy'

sudo dnf install iio-sensor-proxy
```

如果启用了 `updates-testing`，也给它加上同样的 `exclude`。如果提示没有 `dnf config-manager`，先执行 `sudo dnf install dnf5-plugins`。

实测这一步之后：

- 安装选 pocketblue 的 `iio-sensor-proxy-3.9-1`（带 SSC）
- `libssc` 当前 f45 上仍选 Terra 的 `0.4.4`（pocketblue 的 f45 仓库目前只有 0.4.1；其最新 0.4.4 构建未包含 f45 chroot）
- 后续 `dnf upgrade iio-sensor-proxy` 保持 `3.9-1`
- pocketblue/common 的 25 个包名仍然全部可见（`libssc`、`libssc-devel`、`hexagonrpc`、`q6voiced`、`ath10k-shutdown` 等）

Fedora 里依赖 iio 的 `gnome-settings-daemon`、`cinnamon-settings-daemon`、`gnome-shell-extension-screen-autorotate` 都是无版本约束的 Requires，pocketblue 的 3.9-1 能满足。

如果已经装了 Fedora 官方的 3.9-3，执行一次降级：

```bash
sudo dnf downgrade iio-sensor-proxy
```

之后 `dnf upgrade` 不会再把它换回 Fedora 版本。

确认实际选中的是 COPR 版本：

```bash
dnf repoquery --installed --queryformat '%{name}-%{version}-%{release}.%{arch}\n' iio-sensor-proxy
# 应显示 iio-sensor-proxy-3.9-1.aarch64，而不是 3.9-3.fc45
```

### 从旧的 iio-sensor-proxy-ssc 迁移

旧包与 pocketblue 的 `iio-sensor-proxy` 互相冲突，需要先移除再安装：

```bash
sudo dnf remove iio-sensor-proxy-ssc
sudo dnf install iio-sensor-proxy
```

也可以使用 `sudo dnf swap iio-sensor-proxy-ssc iio-sensor-proxy`，但先移除再安装更容易看清 dnf 实际选中的版本。

`wheel` 组免认证 claim sensor 的 `49-iio-sensor-proxy.rules` 已移入 `sheng-sensors`；`sheng-device-support`（原 `sheng-fedora-configs`，新包带 `Obsoletes`/`Provides`，正常升级会自动替换旧包名）只负责设备配置和 helper。

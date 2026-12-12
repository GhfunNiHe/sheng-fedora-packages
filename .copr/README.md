# COPR 构建

构建本仓库全部 11 个包，目标为 Fedora 44、45、Rawhide 的 `aarch64`。支持在 GitHub Actions 手动运行；合并到 `main` 后，包目录、COPR 工作流或 `.copr/` 的推送会自动触发。

## 配置项目

1. 在 [COPR](https://copr.fedorainfracloud.org/) 创建项目，默认名称为 `sheng_fedora_packages`，启用以下三个构建环境：
   - `fedora-44-aarch64`
   - `fedora-45-aarch64`
   - `fedora-rawhide-aarch64`
2. 在 [COPR API 页面](https://copr.fedorainfracloud.org/api/) 获取凭据，在 GitHub 仓库的 **Settings → Secrets and variables → Actions** 中添加 Secrets：`COPR_LOGIN`、`COPR_USERNAME`、`COPR_TOKEN`。
3. 在项目的 **External repositories** 中添加 Terra 仓库地址 `https://repos.fyralabs.com/terra$releasever`，为 `sheng-device-support` 提供 `libssc-devel` 构建依赖。GitHub Release 构建脚本中的源配置不会自动应用到 COPR。
4. 如使用其他项目名，添加 Actions Variable `COPR_PROJECT`，值为 `项目名` 或 `所有者/项目名`。如使用其他 COPR 实例，添加 Secret `COPR_API_URL`。

凭据由 Actions Secrets 注入环境变量，通过进程管道传给 `copr-cli`，不写入仓库或凭据文件。

## 构建流程

采用 [Pocketblue 的 `.copr/Makefile`](https://github.com/pocketblue/packages/blob/703d672e12a20c9c51b01be9d8e9b81f6110d082/.copr/Makefile) 所用的方式：CI 调用 `copr-cli buildscm --method make_srpm`，COPR 拉取触发构建的提交，在包目录执行根目录的 `.copr/Makefile`。

Makefile 用 `spectool` 下载 spec 声明的来源，再由 `rpkg srpm` 生成 SRPM。三个配置包的本地 `usr/`、`etc/` 先打包成 spec 所需的压缩包。SRPM 和二进制 RPM 均在 COPR 中生成，现有 GitHub Release 构建脚本无需修改。

两个 CI 文件的职责是：

| 文件 | 作用 |
| --- | --- |
| [copr-build.yml](../.github/workflows/copr-build.yml) | 定义触发条件、全部包的列表和构建顺序。 |
| [copr-package.yml](../.github/workflows/copr-package.yml) | 共用的单包任务，提交指定提交及包目录，并等待 COPR 返回结果。 |

`libcamera` 与内核并行构建；`libcamera` 结束后提交其余 9 个包，最多同时运行四个任务。`pipewire-plugin-libcamera` 需要 `libcamera` 在三个环境中全部成功，以使用本项目构建的 libcamera 0.8；其他包在 `libcamera` 失败时仍会尝试构建。

`libssc` 改用 Terra 提供的包；键盘、触摸屏、充电模式和设备认证组件随 `main` 合并到 `sheng-device-support`，不再作为独立任务构建。

内核 spec 在构建时通过 `git ls-remote` 查询上游标签，因此提交时开启网络；构建超时为六小时。Actions 等待最多六小时，Actions 超时不会取消已经提交的 COPR 构建。

## 运行和排错

工作流进入默认分支后，在 **Actions → Copr Build → Run workflow** 中选择分支运行。推送触发只针对 `main`；推送 `copr` 分支不会自动构建。

在 Actions 查看提交结果，在 COPR 查看 SRPM 和各 Fedora 环境的构建日志。先修复失败包，再重新运行工作流。项目尚未创建或 Secrets 未配置时，不能提交真实构建。

COPR 提供 RPM 软件仓库；内核沿用 `main` 的 U-Boot 根文件系统 extlinux 启动方式，不再生成 ABL `boot.img`。支持 SSC 的 `iio-sensor-proxy` 继续使用 `pocketblue/common`，设备端安装方法见 [README](../README.md)。

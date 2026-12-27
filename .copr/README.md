# COPR 构建

推送到 `main` 时，COPR 只构建这次推送中有变化的包，目标为 Fedora 44、45、Rawhide 的 `aarch64`。手动运行 **Copr Build** 可构建全部包。

## 配置项目

1. 在 [COPR](https://copr.fedorainfracloud.org/) 创建项目，默认名称为 `sheng_fedora_packages`，启用以下三个构建环境：
   - `fedora-44-aarch64`
   - `fedora-45-aarch64`
   - `fedora-rawhide-aarch64`
2. 在 [COPR API 页面](https://copr.fedorainfracloud.org/api/) 获取凭据，在 GitHub 仓库的 **Settings → Secrets and variables → Actions** 中添加 Secrets：`COPR_LOGIN`、`COPR_USERNAME`、`COPR_TOKEN`。
3. 如使用其他项目名，添加 Actions Variable `COPR_PROJECT`，值为 `项目名` 或 `所有者/项目名`。如使用其他 COPR 实例，添加 Secret `COPR_API_URL`。

凭据由 Actions Secrets 注入环境变量，通过进程管道传给 `copr-cli`，不写入仓库或凭据文件。

## 构建流程

采用 [Pocketblue 的 `.copr/Makefile`](https://github.com/pocketblue/packages/blob/703d672e12a20c9c51b01be9d8e9b81f6110d082/.copr/Makefile) 所用的方式：CI 调用 `copr-cli buildscm --method make_srpm`，COPR 拉取触发构建的提交，在包目录执行根目录的 `.copr/Makefile`。

Makefile 用 `spectool` 下载 spec 声明的来源，再由 `rpkg srpm` 生成 SRPM。三个配置包的本地 `usr/`、`etc/` 先打包成 spec 所需的压缩包。SRPM 和二进制 RPM 均在 COPR 中生成。

两个 CI 文件的职责是：

| 文件 | 作用 |
| --- | --- |
| [copr-build.yml](../.github/workflows/copr-build.yml) | 比较推送前后的提交，选择包并安排构建顺序。 |
| [copr-package.yml](../.github/workflows/copr-package.yml) | 共用的单包任务，提交指定提交及包目录，并等待 COPR 返回结果。 |

每个包使用 `包名/包名.spec` 的目录结构。一次推送中，同一包目录下的多处改动只提交一次构建。只改公共构建配置或仓库文档时不会自动构建。

`sheng-device-support` 依赖 `libssc`，`pipewire-plugin-libcamera` 依赖 `libcamera`。只改使用方时，构建会使用 COPR 仓库已有的库。两者都改时，库在三个目标上全部构建成功后才提交使用方。只改库时不重建使用方。内核可以独立构建。

`libssc` 由本项目构建，开发文件单独提供为 `libssc-devel`。GitHub Release 构建同样先构建并安装这两个包，再构建设备组件。键盘、触摸屏、充电模式和设备认证组件随 `main` 合并到 `sheng-device-support`，不再作为独立任务构建。

内核的设备改动维护在 [sm8550-mainline 的 sheng-7.4 分支](https://github.com/GhfunNiHe/sm8550-mainline/tree/sheng-7.4)。更新内核时，在 [内核 spec](../kernel-sm8550/kernel-sm8550.spec) 中将 `KERNEL_COMMIT` 设为已推送的完整提交 ID，并更新 RPM 版本或发行号。生成 SRPM 时，`spectool` 会按该提交下载源码。

COPR 构建和 Actions 等待的超时时间均为六小时。Actions 超时不会取消已经提交的 COPR 构建。

## 运行和排错

如需全量构建，在 **Actions → Copr Build → Run workflow** 中选择分支运行。

在 Actions 查看提交结果，在 COPR 查看 SRPM 和各 Fedora 环境的构建日志。先修复失败包，再重新运行工作流。项目尚未创建或 Secrets 未配置时，不能提交真实构建。

COPR 提供 RPM 软件仓库；内核沿用 `main` 的 U-Boot 根文件系统 extlinux 启动方式，不再生成 ABL `boot.img`。支持 SSC 的 `iio-sensor-proxy` 继续使用 `pocketblue/common`，设备端安装方法见 [README](../README.md)。

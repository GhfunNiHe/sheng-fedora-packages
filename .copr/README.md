# COPR 构建

COPR 工作流构建本仓库的全部 14 个包，覆盖 Fedora 44、45、Rawhide 的 `aarch64`，包括内核、固件和配置包。合并到 `main` 后，包源码或 COPR 打包配置的推送会自动触发，也可手动运行。

## 构建流程

`.github/workflows/copr-build.yml` 使用 `copr-cli buildscm` 提交源码仓库和本次推送或手动选择的 Git 提交。每个构建请求都指定下面三个 chroot：

```text
fedora-44-aarch64
fedora-45-aarch64
fedora-rawhide-aarch64
```

COPR 项目必须先启用这三个 chroot；`--chroot` 只选择构建目标，不会替项目启用它们。每个包生成一次 SRPM，再由三个目标环境分别编译；`noarch` 包同样提供给三个 Fedora 仓库。SRPM 的生成由 `.copr/make-srpm.sh` 完成：下载 spec 声明的远程源码，收集仓库内补丁和文件，为 `alsa-xiaomi-sheng`、`sheng-sensors`、`sheng-fedora-configs` 打包 `etc/`、`usr/` 源码，然后运行 `rpmbuild -bs`。

普通包先构建 `libssc`，只有三种 chroot 全部成功后才会提交依赖它的 THP 和键盘包；失败时，这两个包的任务会明确报告依赖失败。其他普通包以最多四个并发任务运行；一个包失败不会取消其他独立包。内核独立构建，启用网络并使用六小时的 COPR 构建超时。每个 GitHub Actions 任务最多等待六小时，COPR 的排队时间也会消耗这段等待时间；Actions 超时不会取消已提交的 COPR 构建，可继续在 COPR 页面查看结果。

内核 spec 会在构建目录生成刷机用 `boot.img`，但不把镜像放进 RPM。此工作流提供 COPR RPM；GitHub Release 的引导镜像由 `scripts/ci/build-kernel.sh` 收集，并通过现有 Release 工作流发布。

## 创建 COPR 项目

先用 Fedora 账号登录 COPR，再打开 API 页面：<https://copr.fedorainfracloud.org/api/>。认证信息通过环境变量传入；GitHub Actions 从 Secrets 注入这些变量。`copr-cli` 的 INI 配置通过进程管道提供，不写入仓库或 `~/.config/copr`。

本地操作使用 Bash，安装 `copr-cli` 后，在提示处输入 API 页面给出的值。token 输入不会回显，实际值不出现在命令历史中：

```bash
sudo dnf install copr-cli
read -r -p 'COPR API login: ' COPR_LOGIN
read -r -p 'COPR username: ' COPR_USERNAME
read -r -s -p 'COPR API token: ' COPR_TOKEN
printf '\n'
export COPR_LOGIN COPR_USERNAME COPR_TOKEN
export COPR_API_URL=https://copr.fedorainfracloud.org

copr_cli() {
    command copr-cli --config <(
        printf '[copr-cli]\nlogin = %s\nusername = %s\ntoken = %s\ncopr_url = %s\n' \
            "$COPR_LOGIN" "$COPR_USERNAME" "$COPR_TOKEN" "$COPR_API_URL"
    ) "$@"
}
copr_cli whoami
```

在 GitHub 仓库的 **Settings → Secrets and variables → Actions** 中，按同一份 API 配置添加这些 Secrets。仓库文件只引用 Secret 名称，不填写实际值：

| Secret | 内容 |
| --- | --- |
| `COPR_LOGIN` | COPR API 登录名 |
| `COPR_USERNAME` | COPR 用户名 |
| `COPR_TOKEN` | COPR API token |
| `COPR_API_URL` | 可选；默认 `https://copr.fedorainfracloud.org` |

项目默认为 `sheng_fedora_packages`。如果使用其他名称，在同一设置页面的 **Variables** 中添加 `COPR_PROJECT`，值填写 `project` 或 `owner/project`。

```bash
copr_cli create sheng_fedora_packages \
  --chroot fedora-44-aarch64 \
  --chroot fedora-45-aarch64 \
  --chroot fedora-rawhide-aarch64 \
  --enable-net on \
  --description "Fedora packages for Xiaomi Pad 6S Pro (sheng)"
```

这三个 chroot 需在 COPR 实例可用，并且项目设置中都显示为已启用。源码下载和内核 `%prep` 需要构建网络，项目应开启网络访问。

## 运行工作流

合并到 `main` 后，推送包目录、`.copr/`、本工作流或 `scripts/mkbootimg` 的改动会自动构建全部包。`copr` 分支的推送不会自动触发；其他文档或 GitHub Release 工作流的改动也不会触发。

手动构建时，打开 **Actions → Copr Build → Run workflow**，选择分支并运行。GitHub 要求工作流文件存在于默认分支，才能提供此入口；工作流始终按本次触发的提交构建，不固定源码分支。

`libssc` 同时提供头文件、共享库和 pkg-config 文件；`xiaomi-sheng-thp` 与 `xiaomi-sheng-keyboard-helper` 在三个目标中都依赖它。Fedora 的 `fastrpc` 和 `fastrpc-services` 以及 Pocketblue 提供的启用 SSC 支持的 `iio-sensor-proxy` 来自外部仓库，不由此项目构建。传感器代理的安装方法见[主 README](../README.md#传感器代理使用-pocketblue-的-iio-sensor-proxy)。

## 打包验证和分发许可

本地可对单个 spec 生成 SRPM；`COPR_STUB_SOURCES=1` 仅用空文件替代远程源码，不能验证实际下载、补丁应用或二进制编译：

```bash
COPR_STUB_SOURCES=1 bash .copr/make-srpm.sh libssc/libssc.spec /tmp/libssc-srpm
```

当前自动化会尝试全部包。构建能力和公开分发许可是不同问题：`sheng-devauth`、`sheng-fedora-configs`、`sheng-sensors`、`xiaomi-charger-mode`、`xiaomi-sheng-firmware` 的 spec 标记 `License: Unknown`，传感器配置和厂商固件还需要核实来源及再分发权。需要在公开项目发布这些包前完成许可证核查。

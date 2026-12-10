## ⚠️警告
由于项目所有者换设备出了，在 `7f8b488` 的提交后的更改可能得不到测试验证，请自行测试，有问题请在 [issues](https://github.com/GhfunNiHe/sheng-fedora-packages/issues) 提出

## 构建和下载

普通 RPM 和内核分别构建，各 Fedora 版本使用对应的容器。工作流支持手动运行，`main` 上相关文件变更也会自动触发；PR 运行构建检查，合并后才发布产物。

| Fedora | 普通 RPM 工作流 | 内核工作流 | 下载入口 |
| --- | --- | --- | --- |
| 44 | [fedora-44.yml](.github/workflows/fedora-44.yml) | [fedora-44-kernel.yml](.github/workflows/fedora-44-kernel.yml) | [fedora-44-rpm](https://github.com/GhfunNiHe/sheng-fedora-packages/releases/tag/fedora-44-rpm) |
| 45 | [fedora-45.yml](.github/workflows/fedora-45.yml) | [fedora-45-kernel.yml](.github/workflows/fedora-45-kernel.yml) | [fedora-45-rpm](https://github.com/GhfunNiHe/sheng-fedora-packages/releases/tag/fedora-45-rpm) |
| Rawhide | [fedora-rawhide.yml](.github/workflows/fedora-rawhide.yml) | [fedora-rawhide-kernel.yml](.github/workflows/fedora-rawhide-kernel.yml) | [fedora-rawhide-rpm](https://github.com/GhfunNiHe/sheng-fedora-packages/releases/tag/fedora-rawhide-rpm) |

每个下载入口在该版本首次成功发布后创建，之后持续更新。普通包构建更新设备支持 RPM；内核构建更新 `kernel-sm8550` RPM 和 `boot_sheng_dualboot.img`、`boot_sheng_singleboot.img`。两类产物共用同一个 Release，各自替换旧文件，并分别记录源码提交和构建链接。三个标签随成功发布前移，不再按每次构建创建新 Release；Rawhide 标记为预发布。

SRPM 可从对应 Actions 运行的 source packages artifact 下载。手动运行时选择 `main` 才会发布，其他分支只构建；失败构建保留编译缓存供重试使用。

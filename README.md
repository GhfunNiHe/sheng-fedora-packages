## ⚠️警告
由于项目所有者换设备出了，在 `7f8b488` 的提交后的更改可能得不到测试验证，请自行测试，有问题请在 [issues](https://github.com/GhfunNiHe/sheng-fedora-packages/issues) 提出

## 依赖：libssc 来自 Terra

`libssc` 不再由本仓库打包，改由 [Terra](https://terra.fyralabs.com) 提供（当前为 0.4.4，含 `libssc` 与 `libssc-devel`）。`iio-sensor-proxy-ssc`、`xiaomi-sheng-thp`、`xiaomi-sheng-keyboard-helper` 依赖它，构建或安装前请先启用 Terra 源：

```bash
sudo dnf install --nogpgcheck --repofrompath 'terra,https://repos.fyralabs.com/terra$releasever' terra-release
```

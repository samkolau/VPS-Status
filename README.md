**简体中文** | [English](README.en.md)

# VPS-Status

一个轻量、只读的 Linux VPS 监控采集器与静态仪表盘，适用于 ARM64 和 AMD64 服务器。

## 项目目标

- **统一代码库**：同时支持 ARM64（aarch64）和 AMD64（x86_64）。
- **独立主机监控**：不依赖任何云服务商。
- **可选云平台集成**：优先规划 OCI 集成。
- **静态 Web 仪表盘**：使用 Apache 或 Nginx，不需要 PHP；不向 Web 服务暴露控制 API 或 Docker Socket。
- **多 VPS 独立运行**：每台 VPS 都可以独立运行采集器，未来可通过中心页面汇总多台服务器经过清理的监控数据。
- **多语言界面**：仪表盘默认简体中文，同时支持英文，并可扩展其他语言。

## 当前状态

**0.2.0 — 自动安装的实时监控仪表盘（候选版本）**

当前版本已提供：

- CPU 使用率和系统负载
- 内存和 Swap 使用情况
- 根分区磁盘使用率
- 网络 RX/TX 流量计数及实时速率
- 系统运行时间、内核版本、CPU 架构和可选主机名
- 原子方式写入 JSON 监控数据
- 仪表盘中英文切换
- systemd timer 每 3 秒调度采集，浏览器每 3 秒刷新
- Ubuntu/Debian 一键安装，自动检测 Apache/Nginx
- 禁止目录列表，仅提供只读静态 Web 页面

以下功能仍属于后续规划，当前尚未实现：Docker 容器监控、长期流量统计、告警、OCI 账号级资源清单与费用统计、多节点集中汇总。

## 界面预览与功能

仪表盘提供 CPU、内存和根分区使用率仪表，以及网络下载（RX）和上传（TX）速率曲线。网络曲线支持鼠标悬停查看采样时间和对应速率。

页面支持三种布局风格：

- **环形仪表**：以圆环显示 CPU、内存和磁盘使用率。
- **经典卡片**：传统信息卡片布局。
- **紧凑布局**：减少页面占用，便于快速查看。

同时支持浅色、深色和跟随系统主题。语言、主题和布局偏好会在浏览器支持 localStorage 时保存。

## 支持的平台

- Ubuntu 24.04 LTS（主要目标平台）
- Debian 12 / 13
- Linux ARM64（aarch64）和 AMD64（x86_64）

采集器仅使用 Python 标准库，不需要针对不同 CPU 架构编译或安装专用二进制文件。

## 安全设计

VPS-Status 采用只读静态仪表盘设计：

- Web 页面不能执行服务器命令、重启服务、修改配置或控制容器。
- 采集器不监听任何网络端口。
- Web 服务账号只能读取经过筛选的公开 JSON 数据目录。
- 采集器状态、配置文件、日志、凭据和 Docker Socket 均不应暴露给 Web 服务账号。
- 安装器不会自动修改云平台安全规则、主机防火墙，也不会自动申请或配置 HTTPS 证书。
- Apache 下的安全响应头（包括 CSP）仅作用于 `/status/` 路径，不会作为全局规则影响同机的其他网站或反向代理。

请勿将内网 IP、公网 IP、用户名、进程命令行、容器环境变量、代理凭据或云 API 密钥写入公开监控数据。

## 安装

适用于 Ubuntu / Debian，使用 root 执行：

```bash
curl -fsSL https://raw.githubusercontent.com/samkolau/VPS-Status/main/install.sh | bash
```

如果当前使用普通用户，也可以通过 sudo 执行：

```bash
curl -fsSL https://raw.githubusercontent.com/samkolau/VPS-Status/main/install.sh | sudo bash
```

安装器会自动选择 Web 服务：

1. 如果 Apache 已经运行，则使用 Apache。
2. 否则，如果 Nginx 已经运行，则使用 Nginx。
3. 如果两者都未安装，则默认安装 Apache。

也可以明确指定 Web 服务。例如，指定 Apache：

```bash
curl -fsSL https://raw.githubusercontent.com/samkolau/VPS-Status/main/install.sh | sudo env VPS_STATUS_WEB_SERVER=apache bash
```

将 `apache` 替换为 `nginx` 即可指定 Nginx。

安装完成后访问：

```text
http://服务器公网IP/status/
```

默认情况下，采集器和浏览器均每 3 秒更新一次。采集器由 systemd service 和 timer 管理，无需手动保持终端运行，也不需要 cron 或 shell 循环。

更多 Web 服务选择、配置和限制说明，请参阅[安装与升级指南](docs/installation.md)。

## 更新升级

直接再次执行相同的一键安装命令即可升级：

```bash
curl -fsSL https://raw.githubusercontent.com/samkolau/VPS-Status/main/install.sh | bash
```

升级时会更新采集器、仪表盘、Web 服务配置和 systemd 单元，同时保留现有节点 ID、显示名称、网卡设置及其他自定义配置。采集间隔会统一更新为 3 秒。

安装器在替换 VPS-Status 自身的 Web 服务配置前会先备份原配置；如果发现同名但无法识别的配置文件，会拒绝覆盖，以避免破坏无关服务配置。

## 配置

主配置文件：

```text
/etc/vps-status/config.json
```

常用配置项：

| 配置项 | 说明 |
| --- | --- |
| `display_name` | 仪表盘显示名称 |
| `network_interface` | 监控网卡，默认 `auto`，自动检测 IPv4 默认路由网卡 |
| `filesystem_path` | 磁盘监控路径，默认根目录 `/` |
| `publish_public_identity` | 是否公开主机名，默认关闭 |

修改配置后，采集器会在下一次定时运行时读取配置。请注意不要在公开数据中添加敏感信息。

## 状态检查

查看采集器定时器：

```bash
systemctl status vps-status-collector.timer --no-pager
```

查看最近一次采集服务状态：

```bash
systemctl status vps-status-collector.service --no-pager
```

查看采集日志：

```bash
journalctl -u vps-status-collector.service -n 30 --no-pager
```

检查公开 JSON 数据是否生成：

```bash
stat /var/lib/vps-status-public/current.json
```

## 网络与 HTTPS

- 安装器不会修改云平台安全列表、云防火墙或主机防火墙规则。
- 使用 HTTP 访问时，需要确保 TCP 80 端口已允许访问。
- 安装器不会自动配置 HTTPS。若需要 HTTPS，请自行准备域名和证书，并配置对应 Web 服务。

## 开发与测试

在 Linux 测试主机上手动运行采集器：

```bash
python3 collector/collector.py --config config/monitor.example.json --output ./data/current.json --state ./data/state.json
```

运行项目测试：

```bash
python -m unittest discover -s tests -v
node --check web/assets/app.js
bash -n install.sh
```

## 许可证

本项目采用 MIT License，详见 [LICENSE](LICENSE)。

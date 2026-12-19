# Raisecom DR5364（EN7528）OpenWrt 移植

瑞斯康达 **DR5364**（中国移动定制，硬件 **M.32 / GD01**）的 OpenWrt 移植成果：设备树、OpenWrt 补丁、rootfs overlay、串口/刷机工具、预编译镜像和完整排障记录。

## 当前状态

- **可正常启动**：OpenWrt SNAPSHOT `r0-14d187f`，Linux `6.18.67`（mipsel，OpenWrt GCC 15.3）
- **启动链**：U-Boot `free bootbase 1.1` → slave 槽 `0x1980000` 的 4 MiB tclinux TRX → squashfs rootfs（mtd7）→ UBIFS overlay（mtd6）
- **管理地址**：**192.168.2.1/24**（DHCP `192.168.2.100–249`）
  - LuCI：<http://192.168.2.1/>（`root` / `openwrt`）
  - SSH：`root@192.168.2.1`（`openwrt`）
  - 串口：`ttyS0`，115200 8N1，root 登录
  - Wi-Fi：SSID `OpenWrt`，WPA2-PSK `dr5364wifi`（2.4G ch1 / 5G ch36）
  - U-Boot 串口：`telecomadmin` / `nE7jA%5m`，提示符 `bldr>`
- **已验证**：DSA 有线、双频 Wi-Fi、LuCI 简体中文、UBIFS overlay 重启持久化、GPHY LAN LED 按端口 link/activity 工作、LAN 地址重启后生效
- 以上账号/密码是本移植镜像的测试默认值，上公网前请修改。

## 实测硬件（M.32 / GD01）

| 项 | 值 |
| --- | --- |
| SoC | EcoNet EN7528，MIPS 1004Kc，4 VPE，无 FPU |
| RAM | 256 MiB DDR3（可用约 244 MiB） |
| Flash | Winbond W25N01G，128 MiB SPI-NAND，128 KiB 擦除块 |
| 有线 | EN7528 内置 GSW（DSA）：`lan1`/`lan2`/`lan3` + `wan`；实测 lan1 协商 1 Gbps |
| Wi-Fi | MT7915 + MT7916（PCIe）；当前双频由 MT7915 DBDC 提供 phy0/phy1 |
| 串口 | `ttyS0 @ 0x1fbf0000`，115200 8N1，3.3V TTL（板内 JP1） |
| 原厂 U-Boot | EN7528 `free bootbase` 1.1，2023-04-20；无 `reset` / `tftp` / `setenv`，有 `go` / `flash` / `xmdm` / `memrl` / `memwl` |

串口接线图：[docs/dr5364_serial_pinout.png](docs/dr5364_serial_pinout.png)。

## 最终 Flash 布局

> 当前设备保留的是下面的旧高位 rootfs 布局；PR 最新 Tclinux-UBI 布局见“上游化布局与真机验证”一节。两者不要混用。


| 偏移 | 内容 | 说明 |
| --- | --- | --- |
| `0x00000000` | 原厂 U-Boot | 未改动 |
| `0x00040000` | 原厂 romfile | 未改动 |
| `0x00080000` | 原厂 master tclinux | 未改动，可回滚 |
| `0x00198000` | **OpenWrt 4 MiB 内核 TRX** | slave 槽，boot flag=1 从这里启动 |
| `0x03280000` | yaffs（原厂 5 MiB） | 保留 |
| `0x03780000` | reservearea（2.25 MiB） | 原厂 Wi-Fi EEPROM 在 `+0x4c000` |
| `0x03c00000` | **rootfs_data**（UBI，16 MiB，mtd6） | `ubi.mtd=6` 自动 attach，挂到 `/overlay` |
| `0x04c00000` | **rootfs**（squashfs，48 MiB 分区，mtd7） | 当前 rootfs 约 5.6 MB |

启动参数写在 DTS `chosen` 里：

```
console=ttyS0,115200n8 root=/dev/mtdblock7 rootfstype=squashfs rootwait ubi.mtd=6
```

## 仓库结构

```
openwrt/target/linux/econet/   最终目标文件（DTS、image/en7528.mk、tclinux-trx.sh、board.d）
openwrt/patches/               对 openwrt/openwrt 的补丁
rootfs-overlay/                /etc/init.d/en7528-wifi、phylans、无线/网络/语言配置、LuCI zh-cn lmo
tools/                         串口抓取、U-Boot 自动进 shell、分段 XMODEM 上传、软复位
build/                         make_lc3_small.py、make_lc3_image.py、openwrt.config
artifacts/                     预编译内核 TRX、rootfs squashfs、SHA256SUMS
docs/                          移植记录、线刷/串口指南、串口接线图
```

### 关于 rootfs-overlay

当前设备上的以下文件在 **UBIFS overlay** 中（不在 squashfs 内），重新刷写 rootfs 后需要重新部署：

- `/etc/init.d/en7528-wifi`：每次启动补写 MT7916 的 PCIe BAR0/2/4，再 `modprobe mt7915e` 并加载 Wi-Fi
- `/etc/init.d/phylans`：为 4 个 GPHY LAN LED 设置 `netdev` trigger、接口绑定和 `link/tx/rx`
- `/etc/config/wireless`、`/etc/config/network`（`192.168.2.1/24`）、`/etc/config/system`、`/etc/config/luci`
- `/usr/lib/lua/luci/i18n/*.zh-cn.lmo`：LuCI 简体中文语言包

## 关键发现

- **内核格式**：EN7528 free bootbase 只接受 LZMA props **`0x5d`**（`lc=3`、`lp=0`、`pb=2`，默认字典 8 MiB）的外层流；OpenWrt 默认 `-lc1 -lp2 -pb2`（`0x6d`）会 `decompression error`。内核 TRX 头 `0x100`，loadaddr `0x80002000`，4 MiB 内核区。
- **U-Boot**：`xmdm <addr> <len>` 十六进制且不带 `0x`，单次约 240 KB 会卡住，需要 128 KB 分段上传；无 `reset`/`reboot` 命令时可直接写 EN7528 复位寄存器（来自内核 `arch/mips/econet/init.c`）：
  - `memwl bfb00040 80000000`（`CR_AHB_RSTCR = 0x1fb00040`，`BIT(31)`）触发 SoC 硬复位，随后 bootloader 按 boot flag 从 slave 槽启动。
- **overlay**：原 rootfs 分区只有 5 MB，后来新增 48 MB rootfs（`0x4c00000`）和 16 MiB UBI `rootfs_data`（`0x3c00000`，mtd6），`ubi.mtd=6` 保证 overlay 重启保留。
- **Wi-Fi**：
  1. MT7916（`0000:01:00.0`）的 PCIe BAR 未由 bootloader 编程，驱动 probe 会硬挂；init 脚本补写 BAR0/BAR2/BAR4 后正常。
  2. `reservearea` 中 `0x4c000` 的 Wi-Fi EEPROM 丢失导致 `eeprom load fail`，已从原厂备份恢复。
  3. DTS 的 `ieee80211-freq-limit` 限制了 5G phy 注册（`wiphy_register -22`），删除后双频 AP 正常。
- **LAN LED**：
  - 先为 4 个 GSW PHY 添加 `gbe-led` pinctrl（`phyN_led1` → gpio31/33/35/37），消除 4 条 `Failed to setup PHY LED pinctrl`；
  - 再启用 `&gsw_phyN_led1` LED 子节点（green / LAN / active-low）；此时出现 4 个 `mt7530-0:..:green:lan-*` LED 类设备；
  - 必须把它们设为 `netdev` trigger，绑定 `lan1/lan2/lan3/wan`，并把 `link/tx/rx` 全部设为 1（`offloaded=1`），LED 才会按端口 link/activity 工作。否则默认 `trigger=none`、`link/tx/rx=0` 会全灭。
  - 上游化等价配置在 `board.d/01_leds` 的 `ucidef_set_led_netdev`（见 `openwrt/.../01_leds`）。
- **LAN 地址**：`network.lan.ipaddr` 从 `192.168.1.1/24` 改为 `192.168.2.1/24`，重启后 `br-lan` 生效；DHCP 自动改成 `192.168.2.100–249`。

## 构建

`openwrt/target/linux/econet/` 下的文件对应上游 `openwrt/openwrt` 的对应路径。`build/openwrt.config` 是本次验证用的完整 `.config`。

参考构建命令（WSL，源码树 `/home/build/openwrt`）：

```sh
cd /home/build/openwrt
make -j$(nproc)
wsl.exe -d Ubuntu-24.04 -- python3 build/make_lc3_small.py  # 路径按实际修改
```

`build/make_lc3_small.py` 会：
- 用 `vmlinuz.bin` + 板级 DTB + jump pad 生成 payload；
- 用 OpenWrt host 的 `lzma` 生成 props `0x5d` 压缩流；
- 调用 `tclinux-trx.sh` 生成 4 MiB TRX，并复制 `root.squashfs`。

脚本里的 `BUILD` / `WINOUT` 是当时环境的绝对路径，使用前按自己的目录修改；`tools/` 下的串口脚本同理（COM 口按实际修改）。

## 上游化布局与真机验证（2026-12-19）

PR 最新版本把 DR5364 改为上游 `Device/tclinux-ubi` 约定：

- U-Boot boot flag 1 → 活动槽 `tclinux_slave`（0x1980000，25 MiB）
- `tclinux_kernel`（0x1980000，4 MiB）+ `ubi`（0x1d80000，21 MiB）
- 工厂镜像写到 0x1980000；内核 TRX 后紧跟 UBI rootfs
- 启动参数：`console=ttyS0,115200n8 ubi.mtd=ubi root=/dev/ubiblock0_0 rootfstype=squashfs rootwait`
- `platform.sh` 支持 `raisecom,dr5364` 的 check/upgrade；实际 `sysupgrade` 与 factory 启动均在真机验证通过
- `pcie0/slot0`（MT7916）当前禁用，双频由 `pcie1/slot1` 的 MT7915 DBDC 提供；不再需要旧布局里的 PCIe BAR 初始化脚本
- `board.d/01_leds`、`02_network` 已补 DR5364 的 LAN LED 和端口配置

测试完成后，这台设备已刷回保留下来的旧高位 rootfs 布局及原配置（192.168.2.1 / Wi-Fi AP）。要试用 PR 布局，使用 `openwrt/` 下的文件重建镜像，并把工厂镜像写到 slave 槽 0x1980000。

## 上游 OpenWrt 提交

对应上游文件：

- `target/linux/econet/dts/en7528_raisecom_dr5364.dts`（新增）
- `target/linux/econet/image/en7528.mk`（新增 `Device/raisecom_dr5364`）
- `target/linux/econet/image/tclinux-trx.sh`（允许内核填满 4 MiB padding 目标）
- `target/linux/econet/base-files/etc/board.d/01_leds`（DR5364 LED netdev 绑定）
- `target/linux/econet/base-files/etc/board.d/02_network`（`lan1 lan2 lan3` + `wan`）

OpenWrt PR（Draft，最新 tclinux-ubi 布局与 sysupgrade 已验证，待补充状态 LED/按键描述）：[openwrt/openwrt#27547](https://github.com/openwrt/openwrt/pull/27547)

当前 PR 状态（2026-12-19）：tclinux-ubi 布局、factory image、sysupgrade 已在真机验证；pcie0/slot0 已禁用，双频由 pcie1 的 MT7915 DBDC 提供，因此不再需要 PCIe BAR 初始化脚本。仍待补充：WPS 按键未描述；部分 GPIO 状态 LED 未做硬件确认（reset 按键按 EN7528 参考设计使用 GPIO0）。完整说明见 [docs/porting-report.md](docs/porting-report.md)。

## 文档与工具

- [docs/porting-report.md](docs/porting-report.md)：从原厂固件到最终系统的六个阶段完整记录（含失败与修正）
- [docs/flash-guide.md](docs/flash-guide.md)：串口接入、U-Boot 命令、备份/回滚与历史刷机说明（早期硬件推断已加更正说明）
- `tools/uart_once.py`、`tools/uart_capture.py`、`tools/reboot_to_uboot.py`、`tools/xmodem_upload_chunks.py`、`tools/uboot_reset.py`：串口/U-Boot 工具链
- `artifacts/SHA256SUMS`：预编译产物校验值

## 参考

- OpenWrt 论坛主题：[Adding Support for RAISECOM DR5364](https://forum.openwrt.org/t/adding-support-for-raisecom-dr5364/173542)
- DR5364 hack note（U-Boot/分区）：<https://gist.github.com/cyyself/6f3544348e27aff2df647ba60cc6cc1c>
- 原厂 DTS dump：<https://gist.github.com/cyyself/cf18a109a0a491c63ddb65d3bef3795f>
- Yuzhii 的 EN7562CT / OpenWrt 研究：<https://yuzhii0718.eu.org/2025/07/10/1/>
- OpenWrt 主线 econet 目标：<https://github.com/openwrt/openwrt/tree/main/target/linux/econet>

## 说明

本仓库只包含移植成果、补丁、脚本、预编译镜像和文档；原厂完整 Flash dump、备用区（含每机 Wi-Fi 校准数据）等厂商固件没有放入仓库。预编译镜像依赖目标机原厂分区（尤其是 `reservearea` 中的 Wi-Fi EEPROM）保持完好。

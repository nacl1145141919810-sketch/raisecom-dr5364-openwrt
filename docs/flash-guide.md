# DR5364（M.32 / GD01）串口接入与 OpenWrt 刷机说明

日期：2026-12-15（最终修订 2026-12-15 晚）

> **注意（历史文档修订）**：本文最初写于硬件实测之前，依据公开 M.20 资料推断，其中 SoC（EN7562CT/ARM）、RAM/Flash 容量、Wi-Fi 型号等早期判断已被本机 M.32(GD01) 实测推翻。本机实际为 EcoNet **EN7528**（MIPS 1004Kc）、256 MB RAM、W25N01G **128 MB** SPI-NAND、MT7915/MT7916。当前可用的移植结果与最终参数见 [porting-report.md](porting-report.md) 和 [README](../README.md)；文中的串口接线、U-Boot 操作和备份思路仍有参考价值。

## 0. 先说结论

- 这台路由器是 **瑞斯康达 DR5364（中国移动定制，硬件版本 M.32(GD01)）**，SoC 是 **Econet/Airoha EN7528**（MIPS 1004Kc，无 FPU）。
- **截至 2026-12，OpenWrt 官方主线没有 DR5364 的设备支持，也没有可直接刷的 DR5364 固件。**
  - 主线 `airoha` 目标的 `en7523` 子目标只有一个设备：`airoha_en7523-evb`（[image/en7523.mk](https://github.com/openwrt/openwrt/blob/main/target/linux/airoha/image/en7523.mk)）。
  - 2023 年的 OpenWrt 论坛移植请求 [Adding Support for RAISECOM DR5364](https://forum.openwrt.org/t/adding-support-for-raisecom-dr5364/173542) 到 2024 年后没有代码提交。
  - 2025–2026 年的独立研究（[Yuzhii 博客](https://yuzhii0718.eu.org/2025/07/10/1/)）能让主线内核启动，但 **以太网/交换机、2.5G PHY、Wi-Fi、NPU 驱动都不通**，还不能算可用固件。
- 所以正确顺序是：**先接串口进 U-Boot、留存备份与启动日志 → 再决定是否投入移植**。现在直接往 NAND 写任何“OpenWrt 镜像”都没有意义，而且会把原厂固件刷坏。
- 公开的 DR5364 全片 dump 来自 **M.20 / PV22**（论坛作者 cyyself 的机器），与你手上的 **M.32(GD01)** 不是同一硬件版本，不能拿它的固件直接回灌。

### 本机（M.32 / GD01）实测记录（2026-12-15）

- CH341A 被识别为 `USB-SERIAL CH341A (COM24)`，VID:PID `1A86:5523`。
- 串口 115200 8N1 接好后，上电时自动发回车即可打断启动，出现 `UserName:` / `Password:`；用 `telecomadmin` / `nE7jA%5m` 登录成功，提示符为 `bldr>`。
- 启动日志与实际器件：
  - `DRAM size=256MB`（公开的 M.20 资料写的是 512MB）。
  - `Detected SPI NAND Flash : _SPI_NAND_DEVICE_ID_W25N01G, Flash Size=0x8000000`（Winbond W25N01G，**128MB**；公开 M.20 为 256MB）。
  - U-Boot 为 ECNT 定制版：`EN7528 ... free bootbase version 1.1`，命令列表只有 `go`、`decomp`、`flash <dst> <src> <len> <oob>`、`xmdm <addr> <len>`、`dump`、`imtd`（原文如此）、`imginfo`、`httpd` 等，**没有 TFTP、没有读 NAND 到内存的命令、没有 env 命令**。
  - `imginfo`：`os1:7.3.251.300_v167`、`os2:7.3.251.300_v167`（双分区）。
- `go` 可以正常启动原厂 Linux；串口 console 会出现 `tc login:`，试过 `CMCCAdmin/aDm8H%MdA`、`telecomadmin/nE7jA%5m`、`user/4f4%hD67`，串口登录均未成功。
- 原厂 Web（192.168.10.1，80 端口，Boa 0.94.13）可用 `user` / `4f4%hD67` 登录，但这是旧版 UI，**没有 `/pc/` 页面，也没有 Web 配置上传/下载入口**；设备管理页 `mag-reset.asp` 只提供 USB 备份/恢复。维护账号 `CMCCAdmin/aDm8H%MdA` Web 登录未成功，Telnet 23 端口保持关闭。

**M.32 实测分区（U-Boot `mtd` 输出，W25N01G 128MB）**

| 分区 | 起始 | 结束 |
| --- | --- | --- |
| bootloader | 0x00000000 | 0x00040000 |
| romfile | 0x00040000 | 0x00080000 |
| kernel | 0x00080000 | 0x003E72F4 |
| rootfs | 0x003E72F4 | 0x011872F4 |
| tclinux | 0x00080000 | 0x01980000 |
| kernel_slave | 0x01980000 | 0x01D80000 |
| rootfs_slave | 0x01D80000 | 0x02160000 |
| tclinux_slave | 0x01980000 | 0x03280000 |
| yaffs | 0x03280000 | 0x03780000 |
| reservearea | 0x06DC0000 | 0x07000000 |

> `go` 使用的启动链是原厂 tclinux 格式，不是 OpenWrt 默认的 FIT/bootm；主线 OpenWrt 的 en7523-evb 镜像是 FIT 格式，直接往 NAND 写不会得到可启动的系统。

## 1. 设备档案

| 项目 | 值 |
| --- | --- |
| 型号 / 运营商 | Raisecom 瑞斯康达 DR5364，中国移动 Wi-Fi 6 千兆双频路由器 |
| 硬件版本 | M.32(GD01) |
| SoC | EcoNet EN7528，MIPS 1004Kc，4 VPE，无 FPU |
| Wi-Fi | MT7915 / MT7916（PCIe），当前由 MT7915 DBDC 提供双频 |
| WAN PHY | 待进一步确认（实测 lan1 为 1 Gbps） |
| 有线口 | 3×1G LAN + 1×WAN（EN7528 内置 GSW，DSA） |
| RAM | **256 MiB** DDR3（M.32 实测；公开 M.20 资料为 512 MiB） |
| Flash | **128 MiB** SPI-NAND，Winbond W25N01G（M.32 实测；公开 M.20 为 256 MiB Micron） |
| 串口 | 板内 JP1 4 个测试点：VCC / TX / RX / GND；**3.3V TTL，115200 8N1** |
| 原厂管理地址 | 192.168.10.1 |
| U-Boot 密码（原厂，M.20 公开资料） | 用户名 `telecomadmin`，密码 `nE7jA%5m` |

> 硬件规格来自 [OpenWrt 论坛的 DR5364 主题](https://forum.openwrt.org/t/adding-support-for-raisecom-dr5364/173542) 与 [cyyself 的 DR5364 hack note](https://gist.github.com/cyyself/6f3544348e27aff2df647ba60cc6cc1c)。U-Boot 密码是 M.20 机器上的值，M.32 需以实际串口为准。

## 2. 串口接线（CH341B）

接线图见同目录 `dr5364_serial_pinout.png`。照片里 JP1 靠上的是 **GND**，往下依次 **RX、TX、VCC**（把照片顺时针转 90° 后，从左到右就是 VCC、TX、RX、GND）。

| 板上 JP1 | 接 CH341B | 说明 |
| --- | --- | --- |
| GND | GND | 第一根先接地，共地 |
| RX | TXD | 交叉接 |
| TX | RXD | 交叉接 |
| VCC | 不接 | 路由器用原装 12V 电源单独供电 |

- 串口参数：**115200 baud，8 数据位，无校验，1 停止位，无流控**。
- 板子是 **3.3V TTL**。CH341B 模块必须是 3.3V 逻辑电平：先用万用表测 CH341B 的 TXD 对 GND 的空闲电压，应约 3.3V。若手上是“CH341A 黑色编程器”并且测得 TXD 空载约 5V，不要直接接：加 1kΩ 串联电阻 + 3.3V 钳位，或换成 3.3V 的 CH340/CH341 USB-TTL 模块。VCC 永远不接。
- 焊盘没有排针，断电后用细线焊 **GND / RX / TX 三个点**即可，VCC 留空。旁边是金属屏蔽罩和 C2039/C2040 等小件，烙铁别碰歪。
- 照片上四个测试点旁边的丝印就是引脚名，焊前对着放大镜/手机再确认一次，尤其是 RX/TX。

## 3. 本机准备与串口工具

1. 装 WCH 的 CH341SER 驱动（Windows 10/11 也可能已自动装好）。设备管理器 → 端口（COM 和 LPT）应出现 `USB-SERIAL CH340 (COMx)` 或 `USB-EPP/I2C...CH341`。CH341 的 USB VID 是 `1A86`。
2. 把 CH341B 插到本机；仅插模块、还没接板子时，本机就能看到 COM 口。
3. 本机当前（2026-12-15 12:44）检测到的只有蓝牙虚拟串口，**尚未检测到 CH341 设备**，说明模块还没插上或驱动没装。
4. 用自带脚本打开串口（pyserial 已装好）：

```powershell
# 列出串口，CH341 会标出 VID:PID=1A86
python .\_dr5364_serial.py --list

# 自动找 CH341 并打开；日志同时写入 _scratch\dr5364-uart-时间.log
python .\_dr5364_serial.py

# 或手工指定端口
python .\_dr5364_serial.py --port COM5
```

脚本：按下回车发送 CR；`Ctrl+]` 退出；收发原始数据全部写进日志。也可以改用 MobaXterm / PuTTY（Serial，115200 8N1，Flow control None），但建议用脚本自动留日志。

## 4. 进 U-Boot，先收集信息

1. 板子断电，接好 GND、RX（→CH341 TXD）、TX（→CH341 RXD）。**不要接 VCC**。
2. 先开串口脚本，看到“Power-cycle the router now”提示后，给路由器上 12V 电。
3. 上电瞬间反复按回车，直到出现 U-Boot 命令行/密码提示。
4. 需要密码时试 `telecomadmin` / `nE7jA%5m`（M.20 公开值）。
5. 登录后**只读**地打这些命令，把完整输出保存下来（发给我即可继续）：

```
help
printenv
```

- `printenv` 里保存着 bootdelay、bootcmd、分区（bootpart）、GPIO 等环境变量；U-Boot 的 `tftpboot` 有可能改动环境变量，所以**先留一份 printenv 文本**。不要在这个阶段敲 `saveenv`、`erase`、`write`。
- U-Boot 有以太网驱动，能走任意 LAN 口 TFTP（来自上面的 gist）。具体 tftp/flash 命令名以 `help` 输出为准。

## 5. 原厂固件备份

### 5.1 走原厂系统的 Telnet（未改任何东西时最省事）

来自 cyyself 的 hack note：

1. 登录 192.168.10.1，在 系统 → 备份 里导出配置文件。
2. 解包/解压后找到类似 `<TelnetEntry Active="No" telnet_username="CMCCAdmin" telnet_passwd="aDm8H%MdA" telnet_port="23" />` 的一项，把 `Active="No"` 改为 `Active="Yes"` 再导回去恢复。
3. `telnet 192.168.10.1`，用 `CMCCAdmin` / `aDm8H%MdA` 登录得到 root shell。
4. 用 `cat /proc/mtd` 看实际分区，再把 `mtd0`…`mtdN` 逐个 dd 出来，经原厂 busybox 的 tftp 或 nc 传到电脑。
5. 备份至少包括 mtd0（bootloader）、romfile、kernel/rootfs、tclinux、data、config、reservearea。每份记下大小并计算 SHA256。

### 5.2 分区表参考（来自 M.20 / PV22 的公开资料，仅作对照）

| 分区 | 名称 | 偏移 | 大小 |
| --- | --- | --- | --- |
| mtd0 | bootloader | 0x0 | 0x80000 |
| mtd1 | romfile | 0x80000 | 0x40000 |
| mtd2 | kernel | 0xC0000 | 0x31CDC9 |
| mtd3 | rootfs | 0x3DCEC4 | 0x15D0000 |
| mtd4 | tclinux | 0xC0000 | 0x1E00000 |
| mtd5 | kernel_slave | 0x1EC0000 | 0x31CDC9 |
| mtd6 | rootfs_slave | 0x21DCEC4 | 0x15D0000 |
| mtd7 | tclinux_slave | 0x1EC0000 | 0x1E00000 |
| mtd8 | data | 0x3CC0000 | 0x400000 |
| mtd9 | config | 0x40C0000 | 0x200000 |
| mtd10 | yaffs | 0x42C0000 | 0x500000 |
| mtd11 | reservearea | 0xDDC0000 | 0x240000 |

你的 M.32 以 `/proc/mtd` 和 U-Boot `printenv` 为准；SPI-NAND 有坏块管理，不要按表中的偏移直接写。

## 6. 为什么现在不能直接线刷 OpenWrt

- OpenWrt 主线的 `airoha` 目标只有 `en7523`、`an7581`、`an7583` 三个子目标；`en7523` 子目标的设备列表里只有 `airoha_en7523-evb` 一块评估板，DR5364 不在其中。
- 论坛移植主题只有 2023 年的 6 楼，之后没有 DTS/驱动提交。
- 独立研究结论：EN7562CT 与 EN7523 同代但不完全兼容，主线缺 EN7562CT 的交换机/NPU/2.5G PHY 驱动；即使勉强启动内核，eth/switch/WLAN 也不工作。Wi-Fi 还需要 PCIe 初始化正确、mt76 能驱动 MT7916/MT7976。
- 因此现在没有可用镜像；任何非 DR5364 的镜像（包括 `en7523-evb`）都只能用于**内存中实验**，不能写进 NAND。

## 7. 后续怎么真正线刷（拿到匹配镜像之后）

1. **内存启动试验**：在 U-Boot 中把匹配的 OpenWrt（FIT 镜像，带 DR5364 DTS）用 `tftpboot` 拉到内存，再 `bootm`。不写 flash，断电即恢复。
2. 确认串口、Flash、网络等关键项可用后，再用 U-Boot 的 flash 写入命令写 kernel/rootfs（命令名以 `help` 为准），**保留 mtd0 bootloader 和备份的 U-Boot env**。
3. 设置 U-Boot 的 bootcmd/bootargs 指向新系统，保存环境变量后重启验证。
4. 如果要推动移植：以 `gist` 里的原厂 DTS 为蓝本，在 OpenWrt 的 `airoha/en7523` 子目标下添加 DR5364 的 DTS、`image/en7523.mk` 设备和板级初始化，并解决 EN7562CT 的以太网/交换机驱动；这是编译开发工作，不是一次刷写能完成的。

## 参考链接

- OpenWrt 论坛：<https://forum.openwrt.org/t/adding-support-for-raisecom-dr5364/173542>
- DR5364 hack note（telnet、U-Boot 密码、分区表）：<https://gist.github.com/cyyself/6f3544348e27aff2df647ba60cc6cc1c>
- 原厂设备树 dump：<https://gist.github.com/cyyself/cf18a109a0a491c63ddb65d3bef3795f>
- Yuzhii 的 EN7562CT / OpenWrt 支持研究：<https://yuzhii0718.eu.org/2025/07/10/1/>
- OpenWrt 主线 airoha 目标：<https://github.com/openwrt/openwrt/tree/main/target/linux/airoha>

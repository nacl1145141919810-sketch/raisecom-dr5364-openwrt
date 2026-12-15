# Raisecom DR5364（M.32/GD01）OpenWrt 移植记录

日期：2026-12-15

## 结论

> 最终状态（2026-12-15 收尾）：OpenWrt 已从 slave 槽正常启动；LAN 管理地址为 **192.168.2.1/24**（DHCP 192.168.2.100–249），LuCI 中文界面与双频 Wi-Fi 正常，UBIFS overlay 重启保留，GPHY LAN LED 按端口 link/activity 工作。

**OpenWrt 已在这台 DR5364 上成功正常启动，并且配置可写持久化（UBIFS overlay 已验证重启保留）。**

- OpenWrt SNAPSHOT（`r0-14d187f`），Linux `6.18.67`（mipsel，OpenWrt GCC 15.3.0）
- 串口登录：`root@OpenWrt:~#`（115200 8N1，root 密码 `openwrt`）
- 网络：`br-lan` = `192.168.2.1/24`；DSA 端口 `lan1/lan2/lan3/wan`，`econet_eth` 已加载
- Overlay：`/dev/ubi0_0`（UBIFS，10.0 MB 可用）挂在 `/overlay`，`overlayfs:/overlay on /`
- 写入 `/root/persist_test` 后 `reboot`，再次登录文件仍在（`persist_ok`）

## 实测硬件（与公开 M.20 资料不同）

| 项 | 实际值 |
| --- | --- |
| SoC | EcoNet EN7528，MIPS 1004Kc，4 VPE，无 FPU |
| 内存 | 256 MB（可用约 244 MB） |
| Flash | Winbond W25N01G，128 MB SPI-NAND，128 KB 擦除块 |
| Wi-Fi（待驱动） | MT7916（PCIe 0000:01:00.0）+ MT7915（PCIe 0000:02:00.0） |
| 无线校准 | `reservearea` 分区偏移 0x4c000（MT7915 头，0x4c020 MT7916 头） |
| 串口 | ttyS0 @ 0x1fbf0000，115200 8N1，3.3V TTL |

## 当前 Flash 布局与内容

| 偏移 | 内容 | 说明 |
| --- | --- | --- |
| 0x00000000 | 原厂 U-Boot | **未改动** |
| 0x00040000 | 原厂 romfile | **未改动** |
| 0x00080000 | 原厂 master 槽（mtd4） | **未改动**，回滚用 |
| 0x00198000（实际 0x1980000） | **OpenWrt 小内核 TRX**（4 MB） | slave 槽，开机 boot flag=1 从这里启动 |
| 0x03280000 | **OpenWrt squashfs rootfs**（2,705,258 字节） | 原 yaffs 分区，`/dev/mtdblock4` |
| 0x03c00000（16 MB） | **UBI rootfs_data**（UBIFS） | mtd6，`ubi.mtd=6` 自动 attach，`/overlay` |

内核启动参数（写在 DTS chosen bootargs 中，U-Boot 自己不注入 bootargs）：

```
console=ttyS0,115200n8 root=/dev/mtdblock4 rootfstype=squashfs rootwait ubi.mtd=6
```

关键成功点：
- U-Boot（EN7528 free bootbase）只接受 **LZMA props 0x5d（lc=3,lp=0,pb=2）** 的流（OpenWrt 默认 `-lc1 -lp2 -pb2`=0x6d 会 `decompression error`）
- 解压后内核约 3.65 MB（与旧可启动内核对齐）；initramfs 内核 6.1 MB 以上会被 U-Boot 解压空间拒绝
- TRX 头 0x100 字节；loadaddr 0x80002000；kernlen 0x3fff00（pad 到 4 MB）
- U-Boot `xmdm` 命令的参数是**十六进制且不带 0x**；传输约 240 KB 会停，需按 128 KB 分段
- 原 DTS 的 `keys` 节点会误报 WPS 按下而进 failsafe，已移除
- rootfs_data 分区被格式化为 UBI，需 `ubi.mtd=6` 让内核自动 attach；否则 OpenWrt 退回 tmpfs overlay
- 内核支持的文件系统只有 squashfs/overlay/ubifs/tmpfs（无 jffs2），所以 overlay 必须用 UBIFS

## 第一阶段结束时的限制（后续阶段已解决）

这一版是**精简验证镜像**，还缺：

- Wi-Fi：`mac80211/cfg80211`、`mt76` 驱动、`wpad`、无线固件都被临时移除以压缩内核，当前**无 Wi-Fi 接口**
- LuCI/Web 管理（未安装，uhttpd 默认可能有但无 LuCI）
- rootfs 分区（原 yaffs，5 MB）空间紧（已用 2.58 MB）；加回 Wi-Fi 固件和 LuCI 前需把 rootfs 迁移到更大的空闲分区
- LED/按键、2.5G（实际硬件只有 1G PHY？待核对）

## 文件与位置

- 工作区构建产物：`owrt-dr5364/out/dr5364-kernel-lc3.trx`、`owrt-dr5364/out/dr5364-rootfs.squashfs`
- WSL 源码树：`/home/build/openwrt`（Ubuntu-24.04 WSL，目标 `econet/en7528`，设备 `raisecom_dr5364`）
- 修改点：`target/linux/econet/dts/en7528_raisecom_dr5364.dts`、`target/linux/econet/image/en7528.mk`、`target/linux/econet/en7528/target.mk`、`target/linux/econet/image/tclinux-trx.sh`、`.config`
- 之前移植资料/原厂备份：NAS `/vol2/1000/dsh/agent-archive/2026-12-08-DR5364-router/`（`flash_dump/` 有 bootloader、romfile、mtd4_tclinux.bin、yaffs、reservearea 备份）
- 验证日志：`_scratch/boot_after_ubi_kernel.bin`、`_scratch/persist_reboot2.bin`、`_scratch/boot_after_small_kernel.bin`（含 failsafe shell 早期记录）

## 回滚说明

- 原厂 `bootloader`、`romfile`、master 槽（mtd4）未动，原厂系统仍在 master。
- 当前正常启动从 slave 槽（boot flag=1）。恢复原厂：用 U-Boot `xmdm+flash` 或 CH341A 编程器，把 NAS 归档的 `flash_dump/mtd4_tclinux.bin` 写回 slave 槽（0x1980000）；把 `mtd8_yaffs.bin` 写回 0x3280000；`reservearea.bin` 写回 0x3780000。`rootfs_data` 分区（0x3c00000）原厂为空，可擦除。
- U-Boot 登录：`telecomadmin / nE7jA%5m`

## 下一步建议

1. 在 WSL 源码中恢复 `mac80211/cfg80211`、`mt76`、`wpad-basic-mbedtls`、`wireless-regdb`、`iw` 等包，编入 Wi-Fi 固件并加载 DTS 中 `slot0/slot1` 无线电节点（MT7916/MT7915 + EEPROM 0x4c000）。
2. 把 rootfs 从 5MB yaffs 分区迁到更大的空闲区域（例如 0x3c00000 之后剩余的 ~70MB），重新定义 DTS 分区，rootfs_data 仍用 UBI 卷。
3. 安装 LuCI（`luci` + `uhttpd`）作为 Web 管理。

## 第二阶段（2026-12-15 晚）：加回 Wi-Fi 与 LuCI 的结果

- 新增 48 MB rootfs 分区（`0x04c00000`–`0x07c00000`，mtd7），cmdline 改为 `root=/dev/mtdblock7`；旧 5 MB rootfs 与 16 MB UBI overlay 保留
- rootfs 已包含：`mac80211/cfg80211`、`mt7915e`、`mt7915`+`mt7916` 固件、`wpad-basic-mbedtls`、`wifi-scripts`、`iw`、`wireless-regdb`、`ppp/pppoe`、`usb2/usb3`、`luci`、`uhttpd`
- **LuCI 可用**：`http://192.168.2.1/`，登录 `root` / `openwrt`（临时密码，建议修改）。首次访问 `/cgi-bin/luci/` 返回 HTTP 403 是 LuCI 未登录时的正常登录页响应
- **网络修复**：OpenWrt 生成的 `/etc/config/network` 里 `br-lan` 只有 `list ports 'eth0'`（DSA CPU 口），导致 lan1-3 一直未接入桥；已在 UCI 中改为 `lan1 lan2 lan3` 并去掉 `eth0`，重启后 `/sys/class/net/br-lan/brif/` 显示 `lan1 lan2 lan3`，`br-lan` 192.168.2.1/24，网线在 **lan1**（carrier=1）
- `uhttpd` 已 `enable`，重启后自动启动（已验证）
- **Wi-Fi 尚未工作**：`mt7915e` 驱动在 probe 早期（日志停在 `mt7915e ... enabling device` 之后）挂死，超过 90 秒无返回，也没有 firmware 请求/错误；与固件是否存在无关。已从 rootfs 的 `/etc/modules.d/` 删除 `mt7915e` 自动加载条目（模块文件与固件仍在 `/lib/modules`、`/lib/firmware`），避免系统开机卡死；手动 `modprobe mt7915e` 仍可复现挂起（日志 `_scratch/wifi_modprobe_test.bin`）
- 待解决：EN7528 PCIe 控制器/PCIe PHY 或 mt76 驱动 probe 兼容问题（相关补丁：`041-v7.3-PCI-mediatek-Add-support-for-EcoNet-EN7528-SoC.patch`；EN751221 有独立 PCIe PHY 驱动，EN7528 未见对应 PHY 驱动）

## 第三阶段（2026-12-15 晚）：Wi-Fi 已跑通

三个根因依次解决：

1. **MT7916（0000:01:00.0）的 PCIe BAR 未编程**：内核枚举后 config 空间 BAR0-4 仍是 `0x0000000c`，驱动访问 0x20000000 硬挂。写入 BAR0=0x2000000c、BAR2=0x2010000c、BAR4=0x2010400c 后 `mt7915e` 不再挂死，能加载 WM/WA 固件。
2. **Wi-Fi EEPROM 丢失**：`reservearea` 偏移 0x4c000（DTS `eeprom_wifi`）当时全是 0xFF，从 NAS 归档的 `reservearea.bin`（2,359,296 字节，EEPROM 头 `15 79 ...`）恢复到 flash `0x3780000`。恢复后 `eeprom load fail` 消失。
3. **DBDC 频段注册失败**：EEPROM 的 `MT_EE_WIFI_CONF` = `0x92 0x52`（MT7915 双频 2.4G + 5G，两个 phy），DTS 的 `ieee80211-freq-limit` 把 0001:01:00.0 限制在 2.4–2.5GHz，导致 5G phy 注册 `wiphy_register` 报 `-22`。删除两个 Wi-Fi 节点的 `ieee80211-freq-limit` 并重编内核后解决。

开机自动加载（保存在 UBIFS overlay 里，重启验证有效）：

- `/etc/init.d/en7528-wifi`（`START=99`，`/etc/rc.d/S99en7528-wifi`）：每次启动先通过 `/sys/bus/pci/devices/0000:01:00.0/config` 补写 MT7916 的 BAR0/2/4，再 `modprobe mt7915e`、`wifi config`、`wifi reload`
- `/etc/config/wireless`：两个 radio 启用，AP 模式，SSID `OpenWrt`，WPA2-PSK，密码 `dr5364wifi`
  - phy0-ap0：2.4GHz 信道 1（2412MHz，20MHz）
  - phy1-ap0：5GHz 信道 36（5180MHz，80MHz）
  - 重启后 `iw dev` 两个 AP 自动恢复，`br-lan` 端口 `phy0-ap0` / `phy1-ap0` 自动加入桥

当前管理入口：
- Web: `http://192.168.2.1/`（LuCI，登录 `root` / `openwrt`，临时密码，建议修改）
- Wi-Fi: SSID `OpenWrt`，密码 `dr5364wifi`（WPA2）
- SSH: `root@192.168.2.1`（密码 `openwrt`）
- 串口: 115200 8N1，ttyS0

遗留/后续：
- `0000:01:00.0`（MT7916，5G）目前只由 `mt7915e_hif` 驱动 enabling device，没有创建独立 wiphy；现在两个 Wi-Fi radio 都来自由 `0001:01:00.0`（MT7915，DBDC 双频）暴露的 phy0/phy1。如需使用 MT7916 这一片射频，还需继续处理它的驱动绑定。
- `/etc/init.d/en7528-wifi` 与无线配置在 overlay，重新刷 rootfs squashfs 不会带走；如需随镜像分发，需要写进 rootfs 构建。
- 关键产物：`owrt-dr5364/out/dr5364-kernel-lc3.trx`（4MB，含 root=/dev/mtdblock7 + 无 freq-limit DTB）、`owrt-dr5364/out/dr5364-rootfs.squashfs`（5.61MB）、`_scratch/reservearea_restore.bin`（原厂 EEPROM 来源）

## 第四阶段：LuCI 简体中文

- 新建 LuCI 的 i18n 目录 `/usr/lib/lua/luci/i18n`，通过 SSH（dropbear）上传了 3 个由 `po2lmo` 编译的 `.lmo`：
  - `base.zh-cn.lmo`（166,620 字节）
  - `firewall.zh-cn.lmo`（19,052 字节）
  - `package-manager.zh-cn.lmo`（3,864 字节）
- 设置 UCI：`luci.main.lang='zh-cn'`，并登记 `luci.languages.zh_cn='简体中文 (Simplified Chinese)'`
- 验证：`curl http://192.168.2.1/cgi-bin/luci/` 返回 `<html lang="zh-cn">`、`<title>OpenWrt | 概览</title>`，登录表单显示“用户名/密码/登录”
- 说明：当前 feed 里 luci-mod-network / luci-mod-status / luci-mod-system 没有单独的 `po/zh_Hans`，页面文字来自 `base` 目录的部分会显示中文，其余部分保留英文
- `.lmo` 与 UCI 配置都在 UBIFS overlay（`/usr/lib/lua/luci/i18n/`），重启保留；清空 overlay 或重新刷写时会需要重新部署

## 第五阶段：GPHY LAN LED pinctrl 初步修复

- 现象：只插一个 LAN 口，四个 LAN 口灯全亮；dmesg 有 4 条 `mdio_bus mt7530-0: Failed to setup PHY LED pinctrl`
- 根因：`mtk-ge-soc.c` 的 EN7528 PHY (`an7581_phy_probe`) 会 `devm_pinctrl_get_select(..., "gbe-led")`；DTS 缺少 `&gsw_phy1..4` 的 `pinctrl-names = "gbe-led"` 与 `phyN_led1` 引脚组
- 从原厂 rootfs（mtd4 内 squashfs）解出 `userfs/led.conf`，确认厂商 LED 代码使用 gpio35(LAN/ETHER)、gpio37(Internet/WAN)、gpio33(Mesh)；结合 EN7528 参考板 `en7528_jiofiber.dtsi` 的映射，加入：
  - `gsw_phy1` → `phy1_led1` → `gpio31`
  - `gsw_phy2` → `phy2_led1` → `gpio33`
  - `gsw_phy3` → `phy3_led1` → `gpio35`
  - `gsw_phy4` → `phy4_led1` → `gpio37`
- 编译、重打包并写入 slave 槽后，`dmesg | grep -c 'PHY LED pinctrl'` = 0；双频 Wi-Fi AP 仍正常（2.4G ch1 / 5G ch36）；但 LAN LED 仍全亮，需继续启用 PHY LED 节点并配置 trigger（见第六阶段）

### 无物理重启时触发 EN7528 硬复位

U-Boot 的 `bldr>` 没有 `reset`/`reboot` 命令，但可写 EN7528 复位寄存器（来自内核 `arch/mips/econet/init.c`：`CR_AHB_RSTCR = CKSEG1ADDR(0x1fb00040)`，`RESET = BIT(31)`）：

```
memwl bfb00040 80000000
```

写入后 SoC 硬复位，bootloader 按 boot flag=1 从 slave 启动新内核。

## 第六阶段：LAN LED 最终配置与 LAN 地址迁移

### GPHY LAN LED

- 只加 `gbe-led` pinctrl 后，`Failed to setup PHY LED pinctrl` 消失但四个 LAN LED 仍全亮：PHY 的外部 LED 控制已打开，但 LED 行为/极性没有对应的 LED 子节点与 trigger。
- 在 DTS 中启用 `&gsw_phy1..4_led1` 子节点（`color = green`、`function = LAN`、`function-enumerator`、`active-low`、`status = "okay"`），见 `openwrt/target/linux/econet/dts/en7528_raisecom_dr5364.dts`。启用后系统出现 4 个 PHY LED 类设备：`mt7530-0:09:green:lan-3`、`mt7530-0:0a:green:lan-2`、`mt7530-0:0b:green:lan-1`、`mt7530-0:0c:green:lan-4`。
- LED 类设备默认 `trigger=none`、`link/tx/rx=0`，会导致 LAN LED 全灭。把四个 LED 设为 `netdev` trigger，绑定 `lan1/lan2/lan3/wan`，并把 `link`、`tx`、`rx` 都设为 1，`offloaded=1` 后按端口 link/activity 工作。
- 本次设备上的持久化脚本为 `/etc/init.d/phylans`（`START=99`，开机等待 `mt7530-*` LED 出现后写 `trigger/device_name/link/tx/rx`）。上游化的等价配置是在 `target/linux/econet/base-files/etc/board.d/01_leds` 中添加 `ucidef_set_led_netdev` 条目（见 `openwrt/`）。
- 重启验证：4 个 LED 的 trigger 均为 `netdev`、`device_name` 对应 `lan1/lan2/lan3/wan`、`link/tx/rx=1`、`offloaded=1`；`dmesg` 中 PHY LED pinctrl 错误为 0。

### LAN 地址迁移

- `network.lan.ipaddr` 从 `192.168.1.1/24` 改为 **`192.168.2.1/24`**，重启后 `br-lan` 生效。
- DHCP 范围自动变为 `192.168.2.100–192.168.2.249`。
- 管理入口：LuCI `http://192.168.2.1/`，SSH `root@192.168.2.1`（密码 `openwrt`）；旧地址 `192.168.1.1` 不再使用。
- 原配置备份在路由器 `/etc/config/network.bak-1681`；管理用 Windows 主机以太网改为静态 `192.168.2.2/24`。

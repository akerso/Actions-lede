#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""给 ImmortalWrt 源码树补全 HINLINK H66K (RK3568) 设备支持。

用法： python3 scripts/port-immortalwrt-h66k.py <immortalwrt 源码目录>

做四件事（全部幂等，重复执行不会产生重复内容）：
  1. 把 U-Boot 的板级 defconfig / u-boot.dtsi 放进 package/boot/uboot-rockchip/src
  2. 在 uboot-rockchip/Makefile 里登记 U-Boot/hinlink-h66k-rk3568 并加入 UBOOT_TARGETS
  3. 在 target/linux/rockchip/image/armv8.mk 里登记 hinlink_h66k 设备
  4. 在 rockchip armv8 的 02_network 里加上网口与 MAC 的板级映射
"""

import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BOARD_DIR = HERE.parent / "board" / "immortalwrt-h66k" / "uboot"

UBOOT_MAKEFILE = Path("package/boot/uboot-rockchip/Makefile")
UBOOT_SRC = Path("package/boot/uboot-rockchip/src")
IMAGE_MK = Path("target/linux/rockchip/image/armv8.mk")
NETWORK = Path("target/linux/rockchip/armv8/base-files/etc/board.d/02_network")
TARGET_MAKEFILE = Path("target/linux/rockchip/Makefile")

UBOOT_BLOCK = """define U-Boot/hinlink-h66k-rk3568
  $(U-Boot/rk3568/Default)
  NAME:=HINLINK H66K
  BUILD_DEVICES:= \\
    hinlink_h66k
endef

"""

DEVICE_BLOCK = """define Device/hinlink_h6xk
  $(Device/rk3568)
  DEVICE_VENDOR := HINLINK
  DEVICE_PACKAGES := kmod-ata-ahci-dwc kmod-drm-rockchip kmod-mt7921e kmod-nvme kmod-r8169 wpad-openssl
endef

define Device/hinlink_h66k
  $(Device/hinlink_h6xk)
  DEVICE_MODEL := H66K
  DEVICE_DTS := rk3568-hinlink-h66k
  SUPPORTED_DEVICES := hinlink,h66k
  UBOOT_DEVICE_NAME := hinlink-h66k-rk3568
endef
TARGET_DEVICES += hinlink_h66k

"""


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")


def insert_before(text: str, anchor: str, new: str) -> str:
    """在唯一锚点之前插入内容；已经紧邻锚点则视为已注入，直接跳过。"""
    if (new + anchor) in text:
        return text
    if text.count(anchor) != 1:
        raise SystemExit(
            "锚点不唯一或不存在，ImmortalWrt 上游结构可能已变化，请检查：\n  %r" % anchor
        )
    return text.replace(anchor, new + anchor, 1)


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit("用法：python3 scripts/port-immortalwrt-h66k.py <immortalwrt 源码目录>")
    root = Path(sys.argv[1]).resolve()
    if not (root / "target" / "linux" / "rockchip").is_dir():
        raise SystemExit("%s 看起来不是 OpenWrt/ImmortalWrt 源码目录" % root)

    # 0. 内核版本自检：H66K 的设备树自 Linux 6.18 起在上游内核里
    kernel_mk = read(root / TARGET_MAKEFILE)
    for line in kernel_mk.splitlines():
        if line.startswith("KERNEL_PATCHVER:="):
            ver = line.split(":=", 1)[1].strip()
            if tuple(int(x) for x in ver.split(".")[:2]) < (6, 18):
                print("警告：当前内核版本 %s 低于 6.18，上游可能还没有 rk3568-hinlink-h66k.dts" % ver)
            else:
                print("[内核] %s，已包含 H66K 设备树（无需额外补丁）" % ver)
            break

    # 1. U-Boot 板级文件
    for f in sorted(BOARD_DIR.rglob("*")):
        if f.is_file():
            rel = f.relative_to(BOARD_DIR)
            dst = root / UBOOT_SRC / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(f, dst)
            print("[uboot] 写入 %s" % (UBOOT_SRC / rel))

    # 2. uboot-rockchip/Makefile
    mk = root / UBOOT_MAKEFILE
    text = read(mk)
    if "U-Boot/hinlink-h66k-rk3568" not in text:
        text = insert_before(text, "# RK3576 boards", UBOOT_BLOCK)
        print("[uboot] 登记 U-Boot/hinlink-h66k-rk3568")
    else:
        print("[uboot] U-Boot/hinlink-h66k-rk3568 已存在，跳过")
    if "  hinlink-h66k-rk3568 \\\n" not in text:
        text = insert_before(
            text, "  graperain-g3568-v2-rk3568 \\\n", "  hinlink-h66k-rk3568 \\\n"
        )
        print("[uboot] UBOOT_TARGETS += hinlink-h66k-rk3568")
    else:
        print("[uboot] UBOOT_TARGETS 已包含 hinlink-h66k-rk3568，跳过")
    write(mk, text)

    # 3. image/armv8.mk 设备定义
    img = root / IMAGE_MK
    text = read(img)
    if "define Device/hinlink_h66k" not in text:
        text = insert_before(text, "define Device/huake_guangmiao-g4c", DEVICE_BLOCK)
        print("[image] 新增设备 hinlink_h66k")
    else:
        print("[image] 设备 hinlink_h66k 已存在，跳过")
    write(img, text)

    # 4. 02_network：WAN=eth0 / LAN=eth1，MAC 取自 eMMC CID
    net = root / NETWORK
    text = read(net)
    text = insert_before(text, "\tradxa,rockpi-e|\\\n", "\thinlink,h66k|\\\n")
    text = insert_before(text, "\tlinkease,easepi-r1|\\\n", "\thinlink,h66k|\\\n")
    write(net, text)
    print("[network] 已加入 hinlink,h66k 的网口与 MAC 映射")

    # 校验
    checks = [
        (root / IMAGE_MK, "TARGET_DEVICES += hinlink_h66k"),
        (root / UBOOT_MAKEFILE, "  hinlink-h66k-rk3568 \\\n"),
        (root / NETWORK, "\thinlink,h66k|\\\n"),
        (root / UBOOT_SRC / "configs" / "hinlink-h66k-rk3568_defconfig", "CONFIG_ROCKCHIP_RK3568=y"),
        (
            root / UBOOT_SRC / "arch" / "arm" / "dts" / "rk3568-hinlink-h66k-u-boot.dtsi",
            "rk356x-u-boot.dtsi",
        ),
    ]
    for path, needle in checks:
        ok = path.is_file() and needle in read(path)
        print("%s %s" % ("[通过]" if ok else "[失败]", path.relative_to(root)))
        if not ok:
            raise SystemExit("校验失败，请检查上面的输出")

    print("\nH66K 支持已注入完成，可以执行 make defconfig / make 编译了。")


if __name__ == "__main__":
    main()

#!/bin/bash
# 对应你现有的 scripts/init-settings.sh：
#   1. 默认网关改成 192.168.2.1
#   2. files/etc/config/* 权限修正
#   3. homeproxy 规则与 DNS（feed 里有 homeproxy 才处理，失败不影响编译）
# 运行目录必须是 ImmortalWrt 源码根目录。

set -u

ROOT=$(pwd)

# ---------- 1. 默认网关 ----------
changed=0
for f in package/base-files/files/bin/config_generate package/base-files/luci/bin/config_generate; do
	if [ -f "$f" ]; then
		sed -i 's/192\.168\.1\.1/192.168.2.1/g' "$f"
		echo "已修改 $f"
		changed=1
	fi
done
if [ "$changed" -eq 0 ]; then
	echo "错误：找不到 config_generate，默认网关没有改成 192.168.2.1"
	exit 1
fi

# ---------- 2. 配置文件权限 ----------
if [ -d files/etc/config ]; then
	chmod 644 files/etc/config/* 2>/dev/null || true
fi

# ---------- 3. homeproxy 规则 ----------
HOMEPROXY_DIR="$ROOT/feeds/luci/applications/luci-app-homeproxy"
RES_DIR="$HOMEPROXY_DIR/root/etc/homeproxy/resources"
DNS_CONFIG_FILE="$HOMEPROXY_DIR/root/etc/config/homeproxy"

if [ -d "$RES_DIR" ]; then
	echo "开始更新 homeproxy 规则 ..."
	WORK=$(mktemp -d)
	if git clone -q --depth=1 --single-branch --branch release \
		https://github.com/Loyalsoldier/surge-rules.git "$WORK/surge"; then
		(
			cd "$WORK/surge" || exit 1
			VER=$(git log -1 --pretty=format:'%s' | grep -o '[0-9]*' | head -n1)
			for f in china_ip4 china_ip6 china_list gfw_list; do
				echo "$VER" > "$f.ver"
			done
			awk -F, '/^IP-CIDR,/{print $2 > "china_ip4.txt"} /^IP-CIDR6,/{print $2 > "china_ip6.txt"}' cncidr.txt
			sed 's/^\.//g' direct.txt > china_list.txt
			sed 's/^\.//g' gfw.txt > gfw_list.txt
			rm -f "$RES_DIR"/*
			cp -f china_ip4.txt china_ip6.txt china_list.txt gfw_list.txt \
				china_ip4.ver china_ip6.ver china_list.ver gfw_list.ver "$RES_DIR"/
		)
		echo "homeproxy 规则已更新"
	else
		echo "警告：surge-rules 下载失败，跳过 homeproxy 规则"
	fi
	rm -rf "$WORK"

	if [ -f "$DNS_CONFIG_FILE" ]; then
		sed -i "s|option dns_server '8.8.8.8'|option dns_server 'https://94.140.14.140/dns-query'|g" "$DNS_CONFIG_FILE"
		sed -i "s|option china_dns_server '223.5.5.5'|option china_dns_server 'https://223.5.5.5/dns-query'|g" "$DNS_CONFIG_FILE"
		echo "homeproxy DNS 已更新"
	fi
else
	echo "跳过 homeproxy：feed 中没有该插件目录"
fi

echo "初始化设置执行成功"

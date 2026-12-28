#!/bin/bash
# 对应你现有的 scripts/install-5G.sh：把 QModem feed 加进 feeds 并全部安装。
# 运行目录必须是 ImmortalWrt 源码根目录。

set -e

if ! grep -qs '^src-git qmodem ' feeds.conf.default; then
	echo 'src-git qmodem https://github.com/FUjr/QModem.git;main' >> feeds.conf.default
fi

./scripts/feeds update qmodem
./scripts/feeds install -a -p qmodem

echo "QModem（5G 模块）支持安装完成"

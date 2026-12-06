#!/bin/bash
set -e
cat > /etc/systemd/system/fmgbridge.service <<'EOF'
[Unit]
Description=FMG bridge (armband link + intent forwarding)
After=network.target

[Service]
User=root
Environment=HOME=/root
ExecStart=/usr/bin/python3 /root/grasp/fmg_bridge.py
Restart=always
RestartSec=2

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable fmgbridge
systemctl restart fmgbridge
sleep 1
systemctl is-active fmgbridge

cat > /etc/systemd/system/switchctl.service <<'EOF'
[Unit]
Description=Grasp pneumatic switch control page
After=network.target

[Service]
Type=simple
User=root
Environment=HOME=/root
WorkingDirectory=/root/grasp
ExecStart=/usr/bin/python3 /root/grasp/switch_control.py
Restart=always
RestartSec=2

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl restart switchctl
sleep 2
systemctl is-active switchctl

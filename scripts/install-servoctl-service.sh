cat > /etc/systemd/system/servoctl.service <<'EOF'
[Unit]
Description=Grip servo (ST3215) control page
After=network.target

[Service]
Type=simple
User=root
Environment=HOME=/root
WorkingDirectory=/root/grasp
ExecStart=/usr/bin/python3 /root/grasp/servo_control.py
Restart=always
RestartSec=2

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable servoctl
systemctl restart servoctl
sleep 2
systemctl is-active servoctl

# FMG Grip Assist · 意图驱动的卒中抓握辅助手套

DDC 2026 地瓜机器人黑客松（2026-12-05—07 · 上海张江科学会堂）参赛作品。
队伍：**地瓜不坏**

> 技术演示项目：仅在健康受试者上验证，不涉及患者试验，不用于诊断或治疗。

## 场景与问题

卒中后患者的手往往「想动却动不了」：肌肉意图还在，手指却不听使唤。
我们用 **FMG（Force Myography，肌肉形变压力传感）** 检测前臂肌肉的
**发力意图**——不是识别手势，而是捕捉「想要握拳/想要张开」的那一瞬间——
再由执行端帮患者完成动作。

## 系统架构

```
8 × FSR402 前臂压力带
      │
      ▼
ESP32-S3（200 Hz 采样，20 字节帧）
      │  BLE / USB（同帧格式，见 fmg/docs/PROTOCOL.md）
      ▼
RDK X5 桥接 fmg_bridge（:8082，USB 优先 / BLE 兜底，独占臂环链路）
      │  SSE /stream（200 Hz 帧流）
      ▼
检测页 http://<rdk>:8082/live（浏览器内 LDA 校准 + 意图识别，含 3D 动作示范）
      │  每次佩戴跑一次 45 秒信号测试即自动训练检测器
      │  POST /api/intent {"cmd":"grip"|"release"}（同源）
      ▼
fmg_bridge 转发（执行端可选：舵机 / 气动 / 两路 / 仅监听）
      ├── 方案 A：气动软体手套（:8080）
      │     LibreZoo voloo 可编程直流开关 ×2
      │     → 370 气泵 + 常开电磁阀（软件 PWM 实现慢充/点放）
      │
      └── 方案 B：舵机外骨骼（:8081）
            微雪 Bus Servo Adapter A（USB→半双工串口总线）
            → ST3215 总线舵机（30 kg·cm）驱动 Penn Figueroa 外骨骼

总控面板 http://<rdk>:8083（聚合三路状态 + 手动控制 + 检测页直达）
```

两路执行端是**并行备选方案**（不是串联），共用同一意图输入。
全闭环已上线：戴臂环 → 校准 → 握拳/张开意图 → 舵机/气动动作，
意图识别在浏览器内完成（LDA，每次佩戴重新训练），执行调度在 RDK。

## 成员与贡献

| 成员 | 分工 |
|---|---|
| 赵轩灿（Eagle，队长） | 执行端硬件集成、RDK X5 控制链路、整机调试 |
| XY | FMG 臂环硬件与固件 |
| 吴卓玥 | FMG 信号链路与检测算法 |
| Changmin Oh | 顾问（adviser） |

## 已有基础（赛前）

- **Penn Figueroa Robotics Lab 手部外骨骼**（开源机械设计，单舵机驱动四指连杆）：
  <https://github.com/penn-figueroa-lab/hand-exoskeleton> —— 我们直接使用其机械方案。
- **FMG 臂环信号链路**（8×FSR402、ESP32-S3 采样固件、20 字节帧协议、BLE 接收器）：
  赛前由队友搭建，仓库 <https://github.com/dd2mf/ddc2026-fmg>（`fmg/` 目录为副本，注明出处）。
- ST3215 / Feetech 总线舵机协议、微雪 Bus Servo Adapter。
- LibreZoo voloo 可编程直流开关（官方 CLI）。

## 现场新增（赛期 48 小时）

- **RDK X5 双网页控制端**（本仓库 `src/rdk/`）：
  - `switch_control.py`（:8080）——气动方案：泵/阀双通道、充气/慢充/保持/放气/急停宏、
    1–2 Hz 软件 PWM 实现缓慢充放、实时电压回读；
  - `servo_control.py`（:8081）——舵机方案：实时位置/负载/电压/温度、
    可拖动进度条直接控位、步进标定、软限位、**过载自动松力矩保护**；
  - `servo_probe.py`——纯 pyserial 的 ST3215 探测/驱动 CLI。
- **舵机端点标定**：安全行程 504–4074（4096 满量程内），网页一键存端点。
- **负载方向位修正**：ST3215 负载寄存器 bit10 为方向标志，修正前读数虚高 14 倍
  （1100 → 实际 76）。
- **抓握实测**：握自动贩卖机饮料瓶，稳定负载 ≈76/1000（约 7.6% 堵转力矩），
  余量充足；速度 300→1000 后动作干脆。
- **供电瓶颈定位与决策**：528 气泵（1.5 A）在细杜邦线上压降 1.9 V（线损 ~3 W，导线烫手），
  现场改用 0.5 A 级 370 气泵绕开瓶颈，而非重焊线束——用时间换可靠性。
- **voloo 开关集成**：npm 包只是启动器，真实逻辑在 linux-arm64 原生二进制；
  开关响应 ~27 ms，支撑 1–2 Hz 软件 PWM。

## 快速开始

```bash
# RDK X5 上（需 pyserial、bleak；voloo 二进制需单独部署到 /root/bin/voloo）
python3 src/rdk/switch_control.py   # 气动控制页 :8080
python3 src/rdk/servo_control.py    # 舵机控制页 :8081
python3 src/rdk/fmg_bridge.py       # FMG 桥接 + 检测页 :8082（检测页在 /live）
python3 src/rdk/panel.py            # 总控面板 :8083
python3 src/rdk/servo_probe.py scan /dev/ttyACM2  # 扫描舵机
python3 src/rdk/smoke_test.py       # 整机冒烟测试（18 项）

# systemd 常驻（RDK 上执行）
bash scripts/install-switchctl-service.sh
bash scripts/install-servoctl-service.sh
bash scripts/install-fmgbridge-service.sh
bash scripts/install-panel-service.sh
```

演示入口：展台演示页 `http://<rdk>:8083`（意图状态球 + 8 通道实时信号 + 执行端状态，
AI for Good 风格，给观众看）；调试控制台 `http://<rdk>:8083/console`（手动控制全部硬件）；
FMG 校准与意图识别 `http://<rdk>:8082/live`。

## 目录

```
src/rdk/        RDK X5 控制端（气动/舵机/桥接/面板四张网页 + 探测工具 + 冒烟测试）
scripts/        systemd 服务安装脚本
fmg/            FMG 臂环固件/协议/接收器（副本，源自 github.com/dd2mf/ddc2026-fmg）
docs/           架构详述、联调指南、AI 原生开发记录
```

## License

MIT（`fmg/` 目录内容同时属于其原始作者，见目录内说明）

# 系统架构详述

## 总体

意图输入（FMG 臂环）与执行输出（气动 / 舵机）解耦：
任何能发出 `grip / release` 指令的上游都可以接进来。
当前上游是两张网页的人工按钮；FMG 自动桥接（fmg_bridge）开发中，
接口约定为 `POST /api/intent {"cmd": "grip"|"release"}`。

## 方案 A：气动软体手套（:8080）

```
3S 锂电 → 12V→5V 降压 → voloo IN → 370 气泵 → 电磁阀（常开）→ 软体手套
RDK X5 ──USB(CDC-ACM)── voloo ×2（泵、阀各一）
```

- **电磁阀为常开型，串在进气路**（泵 → 阀 → 手套）：断电 = 气路通，通电 = 封住。
- 动作宏：
  | 动作 | 气泵 | 电磁阀 |
  |---|---|---|
  | 充气 | 开 | 断电（通） |
  | 慢充 | 1–2 Hz PWM | 断电（通） |
  | 保持 | 停 | 通电（封） |
  | 放气 | 停 | PWM 点放（气从泵回路泄出） |
  | 急停 | 停 | 断电（全开泄压） |
- 充完自动进入保持（停泵 + 阀封）。

### API（:8080）

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/status` | 设备列表（VIN/VOUT/power_state）、通道状态、充气倒计时 |
| GET/POST | `/api/config` | 通道绑定（uid/invert）、`inflate_s`、`deflate_s`、`pwm_duty`、`pwm_period` |
| POST | `/api/cmd` | `{ch: "pump"|"valve", on: bool}` 单通道点动 |
| POST | `/api/macro` | `{action: "grip"|"grip_slow"|"hold"|"release"|"estop"}` |
| POST | `/api/name` | `{uid, nickname}` 写 voloo 设备昵称（持久于设备） |

### voloo 集成

- npm 包 `@librezoo/voloo` 只是启动器；真实逻辑在平台原生二进制
  （`@librezoo/voloo-linux-arm64`），部署到 `/root/bin/voloo` 直接用。
- 集成方式：`voloo --json ls/on/off/status` 子进程调用；响应 ~27 ms，足够 1–2 Hz 软件 PWM。
- systemd 运行需要 `Environment=HOME=/root`（否则报 "No home directory; set VOLOO_HOME"）。

## 方案 B：舵机外骨骼（:8081）

```
3S 锂电 ─直供→ 微雪 Bus Servo Adapter A ─半双工 UART(1 Mbps)─ ST3215
RDK X5 ──USB(CDC-ACM, CH343)──────────────┘
```

- ST3215 协议帧：`FF FF ID LEN INST PARAMS CHK`，`CHK = ~(ID+LEN+INST+PARAMS) & 0xFF`。
- 关键寄存器：
  | 地址 | 含义 |
  |---|---|
  | 0x28 | 力矩使能（1 开 / 0 松） |
  | 0x2A | 目标位置（2B，0–4095） |
  | 0x2E | 运行速度（2B） |
  | 0x38 | 当前位置（2B） |
  | 0x3C | 当前负载（2B，**bit10 = 方向标志**，有效值 `& 0x3FF`，满度 1000 ≈ 堵转） |
  | 0x3E | 电压（1B，0.1 V 单位） |
  | 0x3F | 温度（1B，°C） |

### API（:8081）

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/status` | `pos / load / load_dir / volt / temp / moving / port / error / tripped` |
| GET/POST | `/api/config` | `open_pos / grip_pos / speed / min_limit / max_limit / max_load / servo_id / baud` |
| POST | `/api/move` | `{pos, raw?}` —— raw=true 只钳 0–4095（标定用），否则钳软限位 |
| POST | `/api/macro` | `{action: "grip"|"open"}` |
| POST | `/api/torque` | `{on: bool}` 力矩开关 |

### 安全机制

- **软限位**：宏指令目标钳在 `[min_limit, max_limit]`；jog/拖动用于标定，只钳物理满量程。
- **过载保护**：负载持续 ~1 s 超过 `max_load`（默认 600）→ 自动松力矩，页面警告，
  任意移动指令重新使能。防止夹伤用户手指。
- **急停**（气动页）：停泵 + 阀全开泄压。

## 电源与线径教训

- 528 气泵（3.7–5 V，1.5 A）在细杜邦线回路（~1.3 Ω）上：空载 5.16 V → 带载 3.26 V，
  线损 ~3 W，导线明显发热。**瓶颈在线径，不在电池（3S 30C）也不在开关。**
- 决策：改用 370 气泵（~0.5 A）绕开瓶颈——黑客松时间约束下，绕开 > 重焊。
- ST3215 由 3S 锂电直供（标称 12 V，实测 12.5–12.6 V），不经过降压。
- 12-07 06:30 重焊粗线后重试 528：待测（见下「双泵换向方案」）。
- **热缩管包装翻车**：12-07 热风枪包装洞洞板后稳压模块停振，voloo 量到 VIN 0–0.1 V。
  怀疑热风吹化焊点（虚焊/锡桥）或吹伤模块本体。排查：量电池→模块输入→模块输出三段。
  教训：模块本体用高温胶带遮住再吹，或别包进热缩管。

## 方案 A2：双泵换向（2026-12-07 设计，待上电验证）

粗线重焊后恢复 528 吸气 + 370 放气，**3 口电磁阀当换向**（不是三通）：

```
528 吸气泵 ──> 阀 NO 口（常开）
370 放气泵 ──> 阀 NC 口（常闭）
软体手套  ──> 阀 COM 口（公共）
voloo ×3：528 泵一路、370 泵一路、阀一路
```

| 动作 | 阀 | 528 | 370 | 气路 |
|---|---|---|---|---|
| 吸气 | 断电 | 开 | 停 | 528 → NO→COM → 手套 |
| 放气 | **通电** | 停 | 开 | 手套 → COM→NC → 370 抽走 |
| 保持 | 断电 | 停 | 停 | 手套接停转的 528（死端），靠气密憋压 |
| 急停 | 断电 | 停 | 停 | 同保持；要快泄就手动放气 |

- 阀只在放气那几秒通电，吸气/保持零功耗。
- 双泵永不同时对手套灌/抽，气路无冲突。
- **NO/NC 标法必须现场核对**：接反则吸气/放气互换。
- 测试台 `dual_pump.py`（:8084，独立于 :8080 原版）：吸气/保持/放气/急停 +
  带载电压曲线 + VOUT<3.2 V 掉压自动停泵保护。

## 部署链路

- SFTP 推文件 + systemd 常驻（`switchctl.service` / `servoctl.service`），
  服务重启秒级；板端无外网，所有依赖限标准库 + pyserial。
- 已知坑：Git Bash 会把 `/root/grasp` 参数转成 Windows 路径（`C:/Program Files/Git/...`），
  需要 `MSYS2_ARG_CONV_EXCL='*'`；PowerShell 5.1 发中文 JSON 必须显式 UTF-8 字节。

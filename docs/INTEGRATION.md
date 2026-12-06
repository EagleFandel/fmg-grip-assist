# 联调指南：FMG 检测页面 → RDK 执行端

本文档是 FMG 臂环（dd2mf/ddc2026-fmg）与手部执行端的联调对接说明。
FMG 仓库 README 中预留的 "The glove link … is not defined yet" 即由本桥接服务定义。

**2026-12-07 06:00 更新：模式 C（全集成）已上线。** 检测页面（含校准流程、LDA
训练、3D 动作示范）现在由 RDK 桥接服务自宿主：`http://<RDK>:8082/live`，
意图回传挂钩已内置，开箱即用。下面的 sendGlove 补丁只对在别的机器上跑
原版 `fmg_live.py` 的场景（模式 A/B）仍然适用。

## 链路（模式 C，当前部署）

```
8×FSR402 臂环 ──USB(优先)/BLE(兜底)──> RDK X5 桥接 :8082
   ├─ SSE /stream ──> 浏览器检测页 :8082/live（LDA 校准 + 意图识别）
   │                      │  POST /api/intent {"cmd":"grip"|"release"}（同源）
   │                      ▼
   └─ 桥接转发 ──> 舵机外骨骼 :8081  grip→握紧 / release→张开
                └─> 气动软体手套 :8080  grip→充气 / release→放气
```

桥接身兼两职：独占臂环链路（帧解析、丢帧/坏帧统计），同时扮演原
`fmg_live.py` 的 Web 服务角色（SSE 帧流、带标签 CSV 录制、检测页托管）。
检测页 `src/rdk/fmg_live.html` 是 vendor `live.html` 的补丁版，改动只有：

- `detect()` 意图锁存处加 `post('/api/intent',{cmd:e})`（同源，无需 CORS）
- 头部加回桥接页的链接；错误提示文案指向桥接

录制文件在 RDK 的 `/root/grasp/recordings/`，信号测试存完 CSV 后页面直接
从 `/recordings/<name>.csv` 拉回来训练 LDA，全流程不离开这一块板子。

## 检测页面需要加的代码（约 5 行）——仅模式 A/B 需要

在 `live.html` 中检测器**锁存手套命令**的位置（`detect()` 内
`if(e){DCMD=e;…}` 一行），加一个调用：

```js
// 联调：把意图转发给 RDK 桥接服务
const GLOVE_URL = "http://192.168.127.10:8082/api/intent"; // 换成 RDK 实际 IP
function sendGlove(cmd) { // cmd: "grip" | "release"
  fetch(GLOVE_URL, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ cmd }),
  }).catch(() => {}); // 执行端离线不影响检测页面本身
}
```

- 检测到 **close / 握拳意图**（`e === 'grip'`）→ `sendGlove("grip")`
- 检测到 **open / 张开意图**（`e === 'release'`）→ `sendGlove("release")`

桥接已开 CORS（`Access-Control-Allow-Origin: *`），检测页面可以跑在
任何机器的浏览器里，只要能通过网络访问 RDK 的 8082 端口。

## 三种部署模式

| 模式 | 臂环接哪 | 检测页面跑哪 | 适用 |
|---|---|---|---|
| A 联调 | 队友电脑 USB | 队友电脑原版 fmg_live.py + 上面的补丁 | 改动最小，和队友现有工作流一致 |
| B 演示（无线） | 臂环电池独立 | 任意电脑 `--ble` + 补丁 | 被试者手臂无线，检测在旁观者电脑 |
| C 全集成（当前） | RDK USB（优先）/BLE（兜底） | RDK 自宿主 `:8082/live` | 一块板子跑全链路，演示入口统一 |

模式 A/B 下 RDK 桥接只收 POST，不占用臂环链路，无冲突。
模式 C 下桥接独占臂环：不要再在 RDK 上同时跑 `fmg_live.py`。

## RDK 侧状态确认

- 检测/校准页：`http://<RDK>:8082/live` —— 校准（信号测试）、LDA 训练、意图事件、3D 动作示范
- 桥接状态页：`http://<RDK>:8082` —— 链路状态、8 通道实时值、意图日志、执行端选择（舵机/气动/双路/仅监听）
- 桥接页面上有「模拟 握紧 / 张开」按钮，不接检测页面也能验证转发链路
- 执行端选择存在 `fmg_config.json`，页面下拉框改动即保存

## 联调检查清单（演示当天）

0. **演示入口：展台演示页 `http://<RDK>:8083`**（意图状态球 + 8 通道实时信号，给观众看）；
   调试在 `:8083/console`（手动控制全部硬件 + 检测页直达链接）；
   面板只是聚合代理，挂了就退回 8080/8081/8082 独立页面
1. RDK 上 `systemctl status fmgbridge servoctl switchctl panel` 四个服务都 active
2. 舵机 12V 供电恢复，:8081 页面显示位置/负载正常
3. 桥接页面选执行端（建议先「舵机」单路）
4. 打开 `http://<RDK>:8082/live`，戴臂环跑一遍信号测试（约 45 秒，自动训练 LDA；每次佩戴都要重训）
5. 检测页上方出现 Glove command 状态块后，握拳/张开 → 舵机/气动动作；桥接页面可看到意图日志
6. （备用）先在桥接页面点「模拟 握紧/张开」确认执行端动作

## 故障排查（12-07 凌晨联调实录）

### BLE 连不上：重启服务留下的僵连接

`systemctl restart fmgbridge` 会杀掉进程但 BlueZ 的 BLE 连接不会自动断，
臂环仍认为有客户端而停止广播，表现为 bleak 扫描找不到、bluetoothctl
显示 `Connected: yes`。恢复顺序：

```sh
bluetoothctl disconnect 8C:45:98:8A:76:FD   # 断 BlueZ 侧的僵连接
python3 /root/grasp/esp32_reset.py          # RTS 脉冲重启 ESP32（接 native USB 时）
systemctl restart fmgbridge
```

若断开后仍连不上，基本是 ESP32 的 BLE 协议栈已乱，必须 `esp32_reset.py`
重启芯片（或重新上电）。

### ESP32 native USB 口写不进去（CDC-on-boot 关闭）

臂环固件如果编译时 *USB CDC On Boot = Disabled*，native USB 口只暴露
USB-JTAG 调试单元（303a:1001）：能打开、能收控制线，但数据写入会阻塞
超时，`Serial` 实际走另一个 USB-C 口（UART 桥接芯片，枚举为 ttyUSB*）。
两个选择：把线插到另一个 USB-C 口，或重刷固件时打开 CDC On Boot。
RTS 复位（`esp32_reset.py`）两个口都能用。

### 舵机扫描被 ESP32 端口卡死

`servo_control.py` 掉线重扫时会往每个 ttyACM 写 ping。往 ESP32 口（见上）
写会永久阻塞（pyserial 默认无写超时），扫描线程卡死并占住串口锁，
表现为 /api/macro 全部超时。修复：扫口时 `write_timeout=0.5`，且扫描
不持锁（2026-12-07 已修）。

### 舵机间歇性失联

舵机应答会突然全部消失（所有波特率 ping 不通），过一阵又恢复，
适配器本身不重新枚举——是舵机侧 12V 供电/总线线接触不良，查电源接头。

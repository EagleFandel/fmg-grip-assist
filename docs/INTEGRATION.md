# 联调指南：FMG 检测页面 → RDK 执行端

本文档是 FMG 臂环（dd2mf/ddc2026-fmg）与手部执行端的联调对接说明。
FMG 仓库 README 中预留的 "The glove link … is not defined yet" 即由本桥接服务定义。

## 链路

```
8×FSR402 臂环 ──USB(推荐)/BLE──> 检测页面 live.html（LDA，浏览器内）
                                      │  POST /api/intent {"cmd":"grip"|"release"}
                                      ▼
                          RDK X5 桥接服务 :8082
                              ├─→ 舵机外骨骼  :8081  grip→握紧 / release→张开
                              └─→ 气动软体手套 :8080  grip→充气 / release→放气
```

## 检测页面需要加的代码（约 5 行）

在 `live.html` 中检测器**锁存手套命令**的位置，加一个调用：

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

然后在命令产生处挂钩（变量名以实际代码为准）：

- 检测到 **close / 握拳意图** → `sendGlove("grip")`
- 检测到 **open / 张开意图** → `sendGlove("release")`

桥接已开 CORS（`Access-Control-Allow-Origin: *`），检测页面可以跑在
任何机器的浏览器里，只要能通过网络访问 RDK 的 8082 端口。

## 三种部署模式

| 模式 | 臂环接哪 | 检测页面跑哪 | 适用 |
|---|---|---|---|
| A 联调（推荐先用） | 队友电脑 USB | 队友电脑 | 明天上午联调：改动最小，和队友现有工作流一致 |
| B 演示（无线） | 臂环电池独立 | 任意电脑 `--ble` | 演示日：被试者手臂无线，检测在旁观者电脑 |
| C 全集成（赛后） | RDK USB | RDK 自宿主 | 需要桥接把帧流转播给检测页，避免串口抢占，赛后再做 |

模式 A/B 下 RDK 桥接只收 POST，不占用臂环串口，无冲突。

## RDK 侧状态确认

- 桥接状态页：`http://<RDK>:8082` —— 链路状态、8 通道实时值、意图日志、执行端选择（舵机/气动/双路/仅监听）
- 桥接页面上有「模拟 握紧 / 张开」按钮，不接检测页面也能验证转发链路
- 执行端选择存在 `fmg_config.json`，页面下拉框改动即保存

## 联调检查清单（明天上午）

1. RDK 上 `systemctl status fmgbridge servoctl switchctl` 三个服务都 active
2. 舵机 12V 供电恢复，:8081 页面显示位置/负载正常
3. 桥接页面选执行端（建议先「舵机」单路）
4. 队友检测页面加好 `sendGlove` 挂钩，`GLOVE_URL` 改成现场 RDK 的实际 IP
5. 先在桥接页面点「模拟 握紧/张开」确认执行端动作
6. 队友戴臂环重新训练 LDA（每次佩戴都要重训）
7. 正式跑：意图 → 桥接 → 执行端，桥接页面可看到意图日志

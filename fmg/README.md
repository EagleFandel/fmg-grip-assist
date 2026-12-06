# fmg/ — FMG 臂环固件与协议（副本）

本目录内容源自队友仓库 <https://github.com/dd2mf/ddc2026-fmg>（作者：XY、吴卓玥），
为提交评审打包的只读副本；最新版本以原仓库为准。

- `firmware/fmg_sampler/fmg_sampler.ino` — ESP32-S3 采样固件（8×FSR402，200 Hz）
- `docs/PROTOCOL.md` — 20 字节帧格式与 BLE / UART / USB 三链路说明
- `tools/fmg_ble_receiver.py` — RDK X5 端 BLE 接收器（含 on_frame 钩子）

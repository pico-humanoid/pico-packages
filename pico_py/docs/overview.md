# SDK 概述

`pico_py` 是 PICO-Humanoid 的 Python SDK。在脚本、调试工具或 ROS 2 节点中，可以用同一套接口操作串口设备。SDK 负责收发和数据转换，调用方负责选择串口、波特率和应用配置。

| 模块 | 用途 | 参考 |
| --- | --- | --- |
| `pico_py.imu` | 读取 IMU 数据并发送设备指令，目前提供 CMP10A 协议适配 | [IMU API](./APIs/imu-api.md) |
| `pico_py.mcu` | 解码电机、电源板、BMS 和遥控器遥测，并编码 MIT 电机指令 | [MCU API 与协议](./APIs/mcu-api.md) |

想先验证串口收发，可以运行[快速开始](./quick_start.md)中的示例。需要 ROS 2 话题和服务时，参见 [ROS 2 驱动概述](../../pico_ws/docs/pico_ros2/overview.md)。

[返回 SDK 文档](../README.md)

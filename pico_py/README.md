# PICO-Humanoid Python SDK

`pico_py` 提供 IMU 和 MCU 的串口接口，可在普通 Python 程序中读取传感器与电机反馈、发送设备指令。ROS 2 驱动也通过该 SDK 与硬件通信。

## 文档

- [概述](./docs/overview.md)介绍两个模块的职责。
- [快速开始](./docs/quick_start.md)提供安装、读取与写入示例。
- [IMU API](./docs/APIs/imu-api.md)说明串口操作、CMP10A 指令和数据结构。
- [MCU API 与协议](./docs/APIs/mcu-api.md)说明上下行载荷、量程和 TinyFrame 封装。

ROS 2 接入见[工作空间说明](../pico_ws/README.md)，串口联调见[虚拟 MCU](../pico_tools/virtual_mcu/README.md)。

[项目文档索引](../README.md#文档关系树)

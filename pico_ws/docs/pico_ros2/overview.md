# pico_ros2 概述

[返回 ROS 2 工作空间](../../README.md)

`pico_ros2` 是 PICO-Humanoid 的 ROS 2 底层驱动包。节点通过 [Python SDK `pico_py`](../../../pico_py/README.md) 与硬件通信，将反馈发布为 ROS 2 消息，并将控制指令转发给下位机。

| 节点 | 功能 | 使用说明 |
| --- | --- | --- |
| `imu_driver` | 发布 IMU 加速度、角速度、姿态、磁场和温度，并提供加速度计校准服务。 | [IMU 节点](./Nodes.md#imu-节点) |
| `mcu_driver` | 发布关节反馈、电池、遥控器和设备诊断，可订阅并转发 MIT 电机指令。 | [MCU 节点](./Nodes.md#mcu-节点) |

工作空间中的 `pico_interfaces` 包定义 MCU 下行使用的 [MIT 消息](../pico_interfaces.md)。构建与启动命令见[快速开始](./quick_start.md)。
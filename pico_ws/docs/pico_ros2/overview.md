# 概述

`pico_ros2` 是 PICO-Humanoid 的 ROS 2 底层驱动包。节点通过 Python SDK `pico_py` 读取硬件数据，并将其发布为 ROS 2 消息。

| 节点 | 功能 | 使用说明 |
| --- | --- | --- |
| `imu_driver` | 发布 IMU 加速度、角速度、姿态、磁场和温度，并提供加速度计校准服务。 | [IMU 节点](./Nodes.md#imu-节点) |
| `mcu_driver` | 发布关节反馈、电池、遥控器和设备诊断。串口、量程、关节映射及发布频率可通过 YAML 配置。 | [MCU 节点](./Nodes.md#mcu-节点) |

构建、加载工作空间和运行节点的命令见[快速入门](./quick_start.md)。
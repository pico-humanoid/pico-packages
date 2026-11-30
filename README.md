# PICO-Packages 计算决策单元软件包

PICO-Packages 提供 PICO-Humanoid 上位机软件，包括 Python SDK、ROS 2 驱动和串口联调工具。可直接通过 Python 读取设备和发送指令，也可通过 ROS 2 话题和服务接入机器人控制程序。

## 快速开始

```bash
git clone https://github.com/pico-humanoid/pico-packages.git
```

使用 Python 时从 [SDK 快速开始](./pico_py/docs/quick_start.md) 入手。使用 ROS 2 时先安装 SDK，再按 [ROS 2 快速开始](./pico_ws/docs/pico_ros2/quick_start.md) 构建并启动节点。手边没有下位机时，可以用[虚拟 MCU](./pico_tools/virtual_mcu/README.md)验证串口收发。

## 文档关系树

- [`README.md`](./README.md) · 项目入口
  - [`pico_py/README.md`](./pico_py/README.md) · Python SDK
    - [`docs/overview.md`](./pico_py/docs/overview.md) · 模块职责和使用场景
    - [`docs/quick_start.md`](./pico_py/docs/quick_start.md) · 安装和示例
    - `docs/APIs/`
      - [`imu-api.md`](./pico_py/docs/APIs/imu-api.md) · IMU 接口和 CMP10A 数据结构
      - [`mcu-api.md`](./pico_py/docs/APIs/mcu-api.md) · MCU 接口和上下行串口协议
  - [`pico_ws/README.md`](./pico_ws/README.md) · ROS 2 工作空间
    - `docs/pico_ros2/`
      - [`overview.md`](./pico_ws/docs/pico_ros2/overview.md) · 驱动包和节点概述
      - [`quick_start.md`](./pico_ws/docs/pico_ros2/quick_start.md) · 构建和启动
      - [`Nodes.md`](./pico_ws/docs/pico_ros2/Nodes.md) · 配置、话题、服务和联调
    - [`docs/pico_interfaces.md`](./pico_ws/docs/pico_interfaces.md) · MIT 指令消息
  - `pico_tools/`
    - [`virtual_mcu/README.md`](./pico_tools/virtual_mcu/README.md) · 伪串口和网页联调

## 规划中的策略运行环境

`pico-policy` 是策略运行环境的暂定名称。计划读取 ROS 2 状态话题，执行控制策略并发布电机指令。模型加载、运行参数和部署流程将在功能实现后补充。

## 相关项目

| 项目 | 内容 |
| --- | --- |
| [PICO-Humanoid](https://github.com/pico-humanoid) | 项目总览和各子项目入口 |
| [pico-system](https://github.com/pico-humanoid/pico-system) | Jetson 机载系统和运行环境配置 |
| [pico-firmware](https://github.com/pico-humanoid/pico-firmware) | MCU 固件、CAN 通信和板端联调 |
| [pico-electronics](https://github.com/pico-humanoid/pico-electronics) | 电气设计、供电方案和设备手册 |
| [pico-mechanism](https://github.com/pico-humanoid/pico-mechanism) | 机械设计和装配 |

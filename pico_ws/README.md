# PICO-Humanoid ROS 2 工作空间

`pico_ws` 是仓库内的 ROS 2 工作空间，可直接在此目录运行 `colcon`。节点通过 `pico_py` 接入 IMU 和 MCU，将读数转换为 ROS 2 消息，并向下位机转发 MIT 指令。

| 功能包 | 用途 | 文档 |
| --- | --- | --- |
| `pico_ros2` | IMU 与 MCU 驱动节点 | [概述](./docs/pico_ros2/overview.md) · [快速开始](./docs/pico_ros2/quick_start.md) · [节点说明](./docs/pico_ros2/Nodes.md) |
| `pico_interfaces` | MCU 下行使用的 MIT 指令消息 | [消息接口说明](./docs/pico_interfaces.md) |

## 构建与联调

先按 [Python SDK 快速开始](../pico_py/docs/quick_start.md#sdk-安装)在 ROS 2 使用的 Python 环境中安装同一仓库中的 `pico_py`。以 Humble 为例，构建前先运行 `source /opt/ros/humble/setup.bash`，然后按 [ROS 2 快速开始](./docs/pico_ros2/quick_start.md)构建和启动节点。Jetson 的系统配置见 [pico-system](https://github.com/pico-humanoid/pico-system)。

没有实机时，可用[虚拟 MCU](../pico_tools/virtual_mcu/README.md)验证 MCU 上行遥测和 MIT 下行。

[项目文档索引](../README.md#文档关系树)

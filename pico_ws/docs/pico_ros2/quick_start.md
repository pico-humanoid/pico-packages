# 快速开始

本页用于构建并启动 `pico_ros2` 的 IMU 和 MCU 驱动。包的职责见 [pico_ros2 概述](./overview.md)。

## 构建与加载

在 ROS 2 使用的 Python 环境里[安装 `pico_py`](../../../pico_py/docs/quick_start.md#sdk-安装)。加载 ROS 2 基础环境后，在 `pico_ws` 目录构建并加载工作空间。

```bash
colcon build --packages-up-to pico_ros2
source install/local_setup.bash
```

## 一键启动 IMU 和 MCU

```bash
ros2 launch pico_ros2 bringup.launch.py
```

两个驱动共用一个终端显示日志，按 `Ctrl+C` 一起停止。此入口会启用 MCU 的 MIT 指令订阅，并关闭 `/diagnostics` 发布。用 `--show-args` 查看可用参数。配置覆盖与虚拟串口用法见 [一键启动参数](./Nodes.md#一键启动参数)。

## 启动 IMU

```bash
ros2 run pico_ros2 imu_driver
```

在另一个已加载工作空间的终端运行 `ros2 topic echo /imu/data` 查看测量数据。端口配置和校准命令见 [IMU 节点](./Nodes.md#imu-节点)。

## MCU 上行遥测

```bash
ros2 run pico_ros2 mcu_driver
```

节点自动读取随包安装的 `config/mcu.yaml` 和 `config/ranges.yaml`。收到首帧有效遥测后，节点会打印 `Ready`。在另一个终端用 `ros2 topic echo /joint_states` 查看关节反馈。

联调时也可以使用[虚拟 MCU](../../../pico_tools/virtual_mcu/README.md)。在面板创建串口并开始连续发送，通过 `--ros-args -p port:=绝对路径` 将面板显示的串口路径传给节点。其他启动参数和话题见 [MCU 节点](./Nodes.md#mcu-节点)。

## MCU 下行指令

用 `ros2 run` 单独启动 MCU 时，默认关闭 MIT 下行。启动时加上 `--ros-args -p enable_mit_commands:=true` 即可启用。节点收到首帧有效遥测后开始订阅 `mit_commands`。单帧发送示例和联调步骤见 [MIT 下行指令](./Nodes.md#mit-下行指令)。

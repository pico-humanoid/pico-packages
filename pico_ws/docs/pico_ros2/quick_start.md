# 快速开始

## 构建与设置

> 如果已经针对整个 `src` 完成过 colcon 构建，则可以跳过此步。

在工作空间目录（例如 `pico_ws`）下执行构建：

```bash
colcon build --packages-up-to pico_ros2
```

并设置：

```bash
source install/local_setup.bash
```

## 启动工作状态

### MCU 上行遥测

完整的启动参数、消息字段和故障行为见 [MCU 节点](./Nodes.md#mcu-节点)。

先在 ROS 2 节点使用的 Python 环境安装 `pico_py`。构建并加载工作空间后，使用已安装的参数文件启动：

```bash
ros2 run pico_ros2 mcu_driver --ros-args \
    --params-file "$(ros2 pkg prefix --share pico_ros2)/config/mcu.yaml"
```

用 `-p port:=/dev/ttyUSB1` 或 `-p baudrate:=921600` 覆盖串口设置。节点收到第一帧有效遥测后会记录启动成功。等待有效帧超过 `read_timeout_s` 或串口断开时，节点会记录英文错误、关闭串口并返回非零退出码。

|参数|作用|
|:---|:---|
|`port`、`baudrate`、`read_timeout_s`|串口、波特率和等待下一帧有效遥测的超时秒数。|
|`joint_slots`、`joint_names`|按下标把 MCU 电机槽位映射到关节名。示例槽位为 0 和 31，实机应填入实际槽位及 URDF 关节名。|
|`ranges_file`|`ranges.yaml` 从已安装的 ROS 2 包 `pico_ros2` 的 `share/pico_ros2/config/` 加载。也可以传入项目配置的绝对路径，或者设为空字符串以使用 SDK 默认值。上行量程和 MIT 下行范围共用这个文件，配置须与固件一致。|
|`publish_joint_states`、`publish_battery`、`publish_joy`、`publish_diagnostics`|控制对应话题是否启用。|
|`joint_states_hz`、`battery_hz`、`joy_hz`、`diagnostics_hz`|分别限制各话题的发布频率。`0.0` 表示每个有效帧都可发布，正值表示上限，单位为 Hz。|

|话题|消息类型|默认上限|内容|
|:---|:---|---:|:---|
|`joint_states`|`sensor_msgs/msg/JointState`|不限|已映射且反馈可用的关节名、位置、速度和力矩。|
|`battery_state`|`sensor_msgs/msg/BatteryState`|1 Hz|有效的 BMS 电压、电流、温度和归一化 SOC。|
|`joy`|`sensor_msgs/msg/Joy`|不限|按通道 1～4 排列的四路摇杆值，范围为 −1～1。失联时暂停发布。|
|`/diagnostics`|`diagnostic_msgs/msg/DiagnosticArray`|1 Hz|串口、电机、电源板、BMS 和遥控器的诊断信息。|

实机接入前，确认电机反馈与 URDF 关节的零位、正方向和传动关系。也可用 [虚拟 MCU](../../../pico_tools/virtual_mcu/README.md) 联调。将面板给出的伪串口路径通过 `-p port:=路径` 传入，然后开始连续发送。

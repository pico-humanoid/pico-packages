# 节点构成

## IMU 节点

### 启动 IMU 驱动

```bash
ros2 run pico_ros2 imu_driver
```
也可以附带相应参数：
```bash
ros2 run pico_ros2 imu_driver --ros-args \
--params-file "$(ros2 pkg prefix --share pico_ros2)/config/imu.yaml"
```
其中 `$(ros2 pkg prefix --share pico_ros2)/config/imu.yaml` 可根据需要进行编辑调整。

### 查看 Topic

```bash
ros2 topic list
```
能看到的话题及其数据如下：

| 话题 | 消息类型 | 数据内容 | 启用条件 |
| --- | --- | --- | --- |
| `/imu/data_raw` | `sensor_msgs/msg/Imu` | 三轴加速度（m/s²）、角速度（rad/s），姿态字段标记为不可用 | 默认发布 |
| `/imu/data` | `sensor_msgs/msg/Imu` | 三轴加速度、角速度、姿态四元数 | 默认发布 |
| `/imu/mag` | `sensor_msgs/msg/MagneticField` | 三轴磁场（T） | `publish_mag: true`（默认） |
| `/imu/temperature` | `sensor_msgs/msg/Temperature` | IMU 温度（°C） | `publish_temperature: true`（默认） |

上述话题均可在其他程序中被订阅。

### 查看并使用 Service

```bash
ros2 service list -t
```
可用的服务有 `/imu/calibrate_accel` （类型为 `std_srvs/srv/Trigger`），作用是**执行自动校准**，可用如下命令调用：
```bash
ros2 service call /imu/calibrate_accel std_srvs/srv/Trigger "{}"
```

## MCU 节点

`mcu_driver` 通过串口读取 MCU 遥测，发布关节、电池、遥控器和设备诊断。串口帧和量程编码见 [MCU 上行协议](../../../pico_py/docs/APIs/mcu-api.md#上行协议)。

`mcu_driver` 通过 SDK 接收 `TYPE = 0x01` 的上行遥测。载荷依次为电机有效性掩码、固定设备数据和电机反馈，`joint_slots` 按电机编号映射关节。启用 MIT 指令订阅后，下行使用 `TYPE = 0x02`。

### 启动 MCU 驱动

使用默认参数启动：

```bash
ros2 run pico_ros2 mcu_driver
```

也可以显式加载随包安装的 `mcu.yaml`，并用 `-p` 覆盖单项参数：

```bash
ros2 run pico_ros2 mcu_driver --ros-args \
    --params-file "$(ros2 pkg prefix --share pico_ros2)/config/mcu.yaml" \
    -p port:=/dev/ttyUSB0
```

### 配置参数

| 参数 | 默认值 | 作用 |
| --- | --- | --- |
| `port` | `/dev/ttyUSB0` | MCU 串口路径。 |
| `baudrate` | `921600` | 串口波特率，与 MCU 固件一致。 |
| `read_timeout_s` | `1.0` | 等待下一帧有效遥测的最长时间，单位为秒。 |
| `enable_mit_commands` | `false` | 启用 MIT 指令订阅。 |
| `ranges_file` | `ranges.yaml` | 上行量程和下行范围共用的文件。相对路径从已安装的 ROS 2 包 `pico_ros2` 的 `share/pico_ros2/config/` 解析，也支持绝对路径。留空时使用 Python SDK 的默认值。 |
| `joint_slots` | `[0, 31]` | 参与发布的电机槽位，取值为 0～31。 |
| `joint_names` | `[left_hip_joint, right_hip_joint]` | 与 `joint_slots` 按下标对应的关节名。 |
| `publish_joint_states`、`publish_battery`、`publish_joy`、`publish_diagnostics` | 均为 `true` | 启用对应话题。 |
| `joint_states_hz`、`battery_hz`、`joy_hz`、`diagnostics_hz` | 依次为 `0.0`、`1.0`、`0.0`、`1.0` | 各话题的发布频率上限，单位为 Hz。`0.0` 表示每个可用帧均可发布。 |

`mcu.yaml` 使用 ROS 2 的 `mcu_driver.ros__parameters` 配置结构，可传给 `--params-file`。`ranges.yaml` 使用 SDK 的 `mcu_ranges` 配置结构，由 `ranges_file` 指定。上行量程和下行范围都可逐项覆盖，配置须与固件的串口协议一致。

默认关节映射用于虚拟 MCU 演示。实机配置应填写实际安装的电机槽位与 URDF 关节名，并核对零位、正方向和传动关系。两个数组须等长，槽位和关节名各自不可重复。节点在启动时读取这些参数。

### 查看 Topic

```bash
ros2 topic list
ros2 topic echo /joint_states
```

| 话题 | 消息类型 | 数据内容 | 启用条件 |
| --- | --- | --- | --- |
| `/joint_states` | `sensor_msgs/msg/JointState` | 关节名、位置（rad）、速度（rad/s）与力矩（N·m）。仅包含已配置、反馈有效且三项数值都在量程内的关节。 | `publish_joint_states: true`（默认） |
| `/battery_state` | `sensor_msgs/msg/BatteryState` | BMS 电压（V）、电流（A）、温度（°C）和归一化 SOC（0～1）。反馈无效或电压超量程时跳过该帧。 | `publish_battery: true`（默认） |
| `/joy` | `sensor_msgs/msg/Joy` | `axes` 依次为四路摇杆，范围为 −1～1，`buttons` 为空。遥控反馈无效或通道编码超出正常范围时暂停发布。 | `publish_joy: true`（默认） |
| `/diagnostics` | `diagnostic_msgs/msg/DiagnosticArray` | 串口、已配置电机、电源板、BMS 和遥控器状态。条目可附带温度、供电状态、故障码和保护码。 | `publish_diagnostics: true`（默认） |

话题名称按节点在根命名空间运行时列出。同一帧派生的消息共用节点收到该帧时的 ROS 时间戳。诊断条目用等级区分正常（`OK`）、超量程（`WARN`）、设备故障（`ERROR`）和反馈不可用（`STALE`）。

### MIT 下行指令

在 `mcu.yaml` 中启用 `enable_mit_commands`。全部电机共用 `ranges_file` 加载的下行范围。构建 `pico_ros2` 时同时构建依赖的接口包。

```bash
colcon build --packages-up-to pico_ros2
source install/setup.bash
ros2 interface show pico_interfaces/msg/MitCommands
```

收到首帧有效遥测后，驱动订阅相对话题 `mit_commands`（`pico_interfaces/msg/MitCommands`）。每条消息的 `commands` 数组包含电机编号 `motor_id`、`valid` 和五个浮点 MIT 参数。有效指令的 `motor_id` 须在 `joint_slots` 中配置，每个编号在一条消息中只能出现一次。

一条包含有效指令的消息对应一帧下行数据。`valid=false` 的记录会省略。编号不符合要求或参数超出配置范围时，节点拒绝整条消息。QoS 为 Best Effort、Volatile，队列深度为 1。电机使能和断流处理由 MCU 管理。

### 排查连接问题

收到首帧有效遥测后，节点记录 `Ready: first valid MCU frame received`。等待时间超过 `read_timeout_s` 或串口断开时，节点记录串口路径和错误原因，关闭串口并以非零退出码结束。排查时可先核对设备路径、波特率和发送端是否持续上报。也可以按[快速入门](./quick_start.md#mcu-上行遥测)使用虚拟 MCU 联调。
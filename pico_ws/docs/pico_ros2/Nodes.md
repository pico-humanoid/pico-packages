# 节点构成

本页汇总 `imu_driver` 和 `mcu_driver` 的启动参数、话题、服务及联调命令。构建和加载工作空间见 [ROS 2 快速开始](./quick_start.md)。

## 一键启动参数

[bringup.launch.py](../../src/pico_ros2/launch/bringup.launch.py) 默认并行启动两个驱动。默认 YAML 来自已安装的 `pico_ros2` 包的 `config/` 目录。用以下命令查看参数说明。

```bash
ros2 launch pico_ros2 bringup.launch.py --show-args
```

| 参数 | 作用 | 省略时 |
| --- | --- | --- |
| `enable_imu` | 是否启动 IMU 驱动，填 `true` 或 `false` | `true` |
| `enable_mcu` | 是否启动 MCU 驱动，填 `true` 或 `false` | `true` |
| `imu_params_file` | 指定 IMU 参数 YAML，可传入绝对路径 | 使用包内 `config/imu.yaml` |
| `mcu_params_file` | 指定 MCU 参数 YAML，可传入绝对路径 | 使用包内 `config/mcu.yaml` |
| `imu_port` | 覆盖 IMU 串口路径 | 沿用 YAML |
| `mcu_port` | 覆盖 MCU 串口路径 | 沿用 YAML |
| `imu_baudrate` | 覆盖 IMU 的目标波特率，填设备支持的整数 | 沿用 YAML |
| `mcu_baudrate` | 覆盖 MCU 串口波特率，填与固件一致的整数 | 沿用 YAML |
| `mcu_timeout` | 覆盖 MCU 的 `read_timeout_s`，单位为秒，填有限正数 | 沿用 YAML |

启动参数用 `参数名:=值` 的形式填写。自定义 YAML 中的参数分别放在 `imu_driver` 或 `mcu_driver` 的 `ros__parameters` 下。MCU 默认量程继续由驱动从 `config/ranges.yaml` 加载。

此 launch 固定将 `enable_mit_commands` 设为 `true`，并将 `publish_diagnostics` 设为 `false`，优先于 MCU YAML 里的同名参数。驱动收到首帧有效遥测后才开始订阅 `/mit_commands`。发布指令的方式见 [MIT 下行指令](#mit-下行指令)。

只启动 MCU 并连接虚拟串口时，先在[虚拟 MCU 面板](../../../pico_tools/virtual_mcu/README.md)创建串口并开始连续发送遥测。将 `mcu_port` 换成面板显示的串口路径。

```bash
ros2 launch pico_ros2 bringup.launch.py \
  enable_imu:=false mcu_port:=/home/jetson/.cache/pico/virtual-mcu mcu_timeout:=2.0
```

## IMU 节点

IMU 串口和 CMP10A 数据定义见 [Python SDK IMU API](../../../pico_py/docs/APIs/imu-api.md)。

### 启动 IMU 驱动

直接启动时，节点使用 Python 内置参数，默认型号为 `cmp10a`，串口为 `/dev/ttyUSB0`，目标波特率为 `9600`。

```bash
ros2 run pico_ros2 imu_driver
```

用 `--params-file` 加载随包安装的配置，也可换成自定义 YAML 的绝对路径。

```bash
ros2 run pico_ros2 imu_driver --ros-args \
    --params-file "$(ros2 pkg prefix --share pico_ros2)/config/imu.yaml"
```

| 参数 | 默认值 | 作用 |
| --- | --- | --- |
| `model` | `cmp10a` | 当前支持的 IMU 型号。 |
| `port` | `/dev/ttyUSB0` | IMU 串口路径。 |
| `baudrate` | `9600` | 目标波特率。节点识别到设备使用其他兼容波特率时，会尝试切换、保存并验证。 |
| `frame_id` | `imu_link` | 发布消息使用的坐标系名称。 |
| `publish_mag`、`publish_temperature` | 均为 `true` | 分别控制磁场和温度话题。 |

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
将 IMU 水平静置后，可调用 `/imu/calibrate_accel` 发送加速度计校准指令。服务类型为 `std_srvs/srv/Trigger`。返回成功表示串口写入成功。
```bash
ros2 service call /imu/calibrate_accel std_srvs/srv/Trigger "{}"
```

CMP10A 的校准效果已实测在掉电后消失，重新上电后可再次校准。

## MCU 节点

`mcu_driver` 通过串口读取 MCU 遥测，发布关节、电池、遥控器和设备诊断。串口帧、上行量程和下行编码见 [MCU 协议定义](../../../pico_py/docs/APIs/mcu-api.md#协议定义)。

`mcu_driver` 通过 SDK 接收 `TYPE = 0x01` 的上行遥测。载荷依次为电机有效性掩码、固定设备数据和电机反馈，`joint_slots` 按电机编号映射关节。启用 MIT 指令订阅后，下行使用 `TYPE = 0x02`。

### 启动 MCU 驱动

启动时自动读取随包安装的 `config/mcu.yaml` 和 `config/ranges.yaml`：

```bash
ros2 run pico_ros2 mcu_driver
```

用 `--params-file` 传入自定义节点配置，或用 `-p` 覆盖单项参数：

```bash
ros2 run pico_ros2 mcu_driver --ros-args \
    --params-file /path/to/custom_mcu.yaml \
    -p port:=/dev/ttyUSB0
```

### 配置参数

| 参数 | 默认值 | 作用 |
| --- | --- | --- |
| `port` | `/dev/ttyUSB1` | MCU 串口路径。 |
| `baudrate` | `921600` | 串口波特率，与 MCU 固件一致。 |
| `read_timeout_s` | `5.0` | 等待下一帧有效遥测的最长时间，单位为秒。 |
| `enable_mit_commands` | `false` | 启用 MIT 指令订阅。 |
| `ranges_file` | `ranges.yaml` | 可选的量程文件路径。相对路径从已安装的 `share/pico_ros2/config/` 解析，也支持绝对路径。显式传入空字符串时使用 Python SDK 默认值。 |
| `joint_slots` | `[0, 1, …, 13]` | 参与发布的电机槽位，取值为 0～31。 |
| `joint_names` | 见 `mcu.yaml` | 与 `joint_slots` 按下标对应的关节名。 |
| `publish_joint_states`、`publish_battery`、`publish_joy`、`publish_diagnostics` | 均为 `true` | 启用对应话题。 |
| `joint_states_hz`、`battery_hz`、`joy_hz`、`diagnostics_hz` | 依次为 `20.0`、`1.0`、`20.0`、`1.0` | 各话题的发布频率上限，单位为 Hz。`0.0` 表示每个可用帧均可发布。 |

`mcu.yaml` 提供节点参数。自定义文件传给 `--params-file` 时，使用 `mcu_driver.ros__parameters` 结构，其中未指定的参数沿用随包安装的 `mcu.yaml`。

`ranges.yaml` 的 `mcu_ranges` 中包含上行量程和下行范围。可用 `--ros-args -p ranges_file:=/path/to/custom_ranges.yaml` 更换量程文件。自定义量程文件未填写的字段使用 SDK 内置值，配置须与 MCU 固件一致。文件打不开或内容无效时，节点会报错退出。

默认关节映射覆盖左右各 7 个关节。实际配置应按安装情况填写电机槽位与 URDF 关节名，并核对零位、正方向和传动关系。两个数组须等长，槽位和关节名各自不可重复。节点在启动时读取这些参数。

### 上行遥测话题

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

将 `enable_mit_commands` 设为 `true` 后，节点收到首帧有效遥测时开始订阅相对话题 `mit_commands`，消息类型为 [`pico_interfaces/msg/MitCommands`](../pico_interfaces.md)。QoS 为 Best Effort、Volatile，队列深度为 1。

节点每处理一条包含有效指令的消息，就发送一帧 TinyFrame。控制程序决定发布频率，驱动等到下一条有效消息才会再次发送。`*_hz` 参数用于限制上行话题。电机使能和指令断流处理需由 MCU 固件负责。

`valid: false` 的记录会被省略。含有有效指令的电机必须在 `joint_slots` 中配置。编号重复、编号超出 0～31 或有效指令参数超出配置范围时，整条消息会被拒绝。空消息和全部标为无效的消息不会产生下行帧。

#### 用虚拟 MCU 验证

在[虚拟 MCU 面板](../../../pico_tools/virtual_mcu/README.md)创建串口并开始连续发送遥测，然后用下列命令启动节点。把示例路径换成面板显示的串口路径。

```bash
ros2 run pico_ros2 mcu_driver --ros-args \
    -p port:=/home/jetson/.cache/pico/virtual-mcu \
    -p enable_mit_commands:=true
```

看到 `Ready` 后，在另一个已加载工作空间的终端发布一条测试消息。该消息只给电机 0 设置 `+0.1 N·m` 的前馈力矩，其余四项为零。

```bash
ros2 topic pub --once --qos-reliability best_effort /mit_commands pico_interfaces/msg/MitCommands \
    '{commands: [{motor_id: 0, valid: true, k_p: 0.0, k_d: 0.0, q_r: 0.0, dq_r: 0.0, tau_ff: 0.1}]}'
```

在面板的「MIT 指令接收」中核对电机编号和解码值。显示值可能因量化略有偏差。

### 排查连接问题

收到首帧有效遥测后，节点记录 `Ready: first valid MCU frame received`。等待时间超过 `read_timeout_s` 或串口断开时，节点记录串口路径和错误原因，关闭串口并以非零退出码结束。排查时可先核对设备路径、波特率和发送端是否持续上报。也可以按[快速入门](./quick_start.md#mcu-上行遥测)使用虚拟 MCU 联调。
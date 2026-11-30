# `mcu` 包

本页定义 `pico_py.mcu` 的读写接口，以及 Jetson 与 MCU 之间的遥测和 MIT 指令格式。Jetson 与 MCU 固件必须使用一致的帧格式和数值范围。固件侧开发与联调资料见 [pico-firmware](https://github.com/pico-humanoid/pico-firmware)。

[返回 SDK 文档](../../README.md) · [SDK 读写示例](../quick_start.md#示例程序) · [ROS 2 MCU 节点](../../../pico_ws/docs/pico_ros2/Nodes.md#mcu-节点) · [虚拟 MCU](../../../pico_tools/virtual_mcu/README.md)

## API 说明

### `Mcu` 模块 

#### `Mcu(port, baudrate, *, framer=None, ranges=None)`

- 作用：配置 MCU 串口和上行数据解码。
- 参数：`port` 为串口名，`baudrate` 与 MCU 固件一致。`framer` 默认使用 `TinyFrameFramer`，可传入实现 `McuFramer` 的实例。`ranges` 接收 `McuRanges`，用于上行解码和下行编码。省略时使用协议默认值。
- 示例：

  ```python
  from pico_py.mcu import Mcu, OutOfRange

  with Mcu("/dev/ttyUSB0", baudrate=921600) as mcu:
      motor = mcu.read_data().motor[0]
      if motor.valid:
          if isinstance(motor.speed, OutOfRange):
              print("speed out of range:", motor.speed.value)
          else:
              print(f"{motor.speed:.2f} rad/s")
  ```

#### `Mcu.connect()`

- 作用：打开串口。
- 参数：无。
- 返回：成功返回 `True`，打开失败抛出串口异常。`with` 会自动调用。

#### `Mcu.read_frame(timeout=1.0)`

- 作用：读取下一帧通过校验的上行数据。
- 参数：`timeout` 为等待有效帧的秒数，默认 `1.0`。
- 返回：通过校验的原始遥测载荷（`bytes`）。超时抛出 `TimeoutError`，未连接抛出 `RuntimeError`。

#### `Mcu.read_data(timeout=1.0)`

- 作用：读取并解码下一帧上行数据。
- 参数：`timeout` 同 `read_frame()`。
- 返回：`McuData`，对应一整份上行载荷。

#### `Mcu.write_commands(controller)`

- 作用：通过同一串口发送一帧 `TYPE = 0x02` 的 MIT 指令。
- 参数：`controller` 为电机编号到 `MitCommand` 的映射。编码使用创建 `Mcu` 时指定的 `ranges`。
- `MitCommand` 的 `k_p`、`k_d`、`q_r`、`dq_r`、`tau_ff` 使用物理单位，对应[下行协议](#下行协议)中的五个参数。`valid` 默认为 `False`，仅在 `valid=True` 时写入该电机的指令记录。
- 返回：`None`。编号无效或参数超出配置范围时拒绝整帧。未打开串口、写入超时或短写时抛出异常。

```python
from pico_py.mcu import Mcu, MitCommand

with Mcu(port, baudrate=921600) as mcu:
    mcu.write_commands(controller)
```

`controller` 由应用生成，例如 `{i: MitCommand(k_p=kp, k_d=kd, q_r=q, dq_r=dq, tau_ff=tau, valid=True)}`。

#### `Mcu.close()`

- 作用：关闭串口并清空待取载荷和解析状态。
- 参数：无。
- 返回：`None`。退出 `with` 时自动调用。

### `payload` 模块

#### `McuRanges.from_mapping(values)`

- 作用：按键覆盖上行默认量程和下行默认范围。省略的键使用 SDK 默认值。参数见[上行协议](#上行协议)和[下行协议](#下行协议)。
- 参数：`values` 为调用方从 YAML 或其他配置来源读取的量程字典，例如 `{"MIN_SPEED": -40, "MAX_SPEED": 40, "MAX_KP": 600}`。
- 返回：可传给 `Mcu(..., ranges=...)` 的 `McuRanges`。未知键、非有限数值或无效量程抛出 `ValueError`。配置须与 MCU 固件一致。

#### `payload.decode_payload(payload, *, ranges=None, frame_type=0x01)`

- 作用：离线解码已提取的 PICO 载荷。
- 参数：`payload` 为已提取的上行遥测载荷，`frame_type` 默认为 `0x01`。`ranges` 省略时使用默认量程。
- 返回：`McuData`。载荷长度错误时抛出 `ValueError`。

#### `payload.encode_mit_payload(controller, *, ranges=None)`

- 作用：按 `ranges` 中对所有电机共用的范围量化有效指令并组装下行载荷。省略 `ranges` 时使用默认范围。
- 返回：掩码及其后指令记录的 `bytes`，适合离线检查编码。

### `tinyframe` 模块

- `Mcu` 默认使用 `TinyFrameFramer`。直接操作串口字节流或解析抓包时，可以单独创建解析器。
- 导入方式：

  ```python
  from pico_py.mcu.tinyframe import TinyFrameFramer
  ```

#### `TinyFrameFramer()`

- 作用：创建一个解析器，用于识别和校验 `TYPE = 0x01` 的 TinyFrame 上行帧。
- 参数：无。

#### `TinyFrameFramer.feed(data)`

- 作用：接收一批原始字节，校验帧头和载荷的 CRC，并保留未收完的帧供下次继续解析。
- 参数：`data` 为从串口读取或抓取的字节（`bytes`），可以包含半帧或多帧。
- 返回：按接收顺序排列的有效载荷列表（`list[bytes]`）。本次没有提取到有效帧时返回空列表。

#### `TinyFrameFramer.feed_frames(data)`

- 作用：与 `feed()` 使用同一接收缓冲区，同时保留帧头中的消息类型。
- 返回：`list[TelemetryFrame]`，每项包含 `frame_type` 和 `payload`，可传给 `payload.decode_payload()` 做离线解码。

#### `TinyFrameFramer.reset()`

- 作用：清空解析器中保留的字节。重新连接串口或开始解析另一份抓包时可调用。
- 参数：无。
- 返回：`None`。

### 数据格式

|字段|包含的数据|
|:---|:---|
|`data.motor[i]`|按电机编号索引的 32 个元素，`i` 为 0～31。包含位置 `position`（rad）、速度 `speed`（rad/s）、力矩 `torque`（N·m）、温度 `temperature`（°C）、故障码 `error`、运行状态 `state` 和 `valid`。|
|`data.board`|输入电压 `input_voltage`、母线电压 `motor_voltage`（V）、电流 `current`（A）、温度 `temperature`（°C）、故障码 `error`、供电状态 `state` 和 `valid`。|
|`data.battery`|电压 `voltage`（V）、电流 `current`（A，充电为正）、剩余电量 `soc`（整数百分比）、温度 `temperature`（°C）、保护码 `protection` 和 `valid`。|
|`data.remote`|四路摇杆 `ch1`～`ch4`（有符号整数百分比）和 `valid`。|

- `.valid` 表示对应设备的反馈有效性。使用该组数据前先检查此标志。变长上行帧省略的电机记录返回 `valid=False`，其测量值、故障码和状态为 `None`。
- 按量程配置换算的字段，在量程内返回 `float`，两个超量程保留码分别返回 `OutOfRange.BELOW` 和 `OutOfRange.ABOVE`。

## 协议定义

### TinyFrame 消息类型

PICO 串口协议使用以下两种 `TYPE`。`N` 为该帧电机掩码中置 `1` 的位数。

|`TYPE`|方向|用途|载荷长度|
|:---:|:---|:---|---:|
|`0x01`|MCU → Jetson|[变长上行遥测](#上行协议)|`23 + 8 × N` 字节|
|`0x02`|Jetson → MCU|[MIT 下行指令](#下行协议)|`4 + 10 × N` 字节|

帧内偏移 `0` 是固定的起始字节 `SOF = 0x01`，偏移 `5` 是消息类型 `TYPE`。

### 上行协议

#### 数据内容
- 电机信息：字段 `motor[i]`（i=0,1,...,31）
    |代号|数据名称|含义|内容|单位|大小 (bit)|
    |:---:|:---:|:---:|:---:|:---:|:---:|
    |01|`motor[i].position`|电机位置反馈|`0x0001`～`0xFFFE` 线性对应 `MIN_POSITION`～`MAX_POSITION`|$\mathrm{rad}$|16 (uint16)|
    |02|`motor[i].speed`|电机速度反馈|`0x0001`～`0xFFFE` 线性对应 `MIN_SPEED`～`MAX_SPEED`|$\mathrm{rad/s}$|16 (uint16)|
    |03|`motor[i].torque`|电机力矩反馈|`0x0001`～`0xFFFE` 线性对应 `MIN_TORQUE`～`MAX_TORQUE`|$\mathrm{N\cdot m}$|16 (uint16)|
    |04|`motor[i].temperature`|电机温度|`0x01`～`0xFE` 线性对应 `MIN_MOTOR_TEMP`～`MAX_MOTOR_TEMP`|$\mathrm{^\circ C}$|8 (uint8)|
    |05|`motor[i].error`|电机故障码|`0x00` 表示未报告电机故障，故障码具体含义见[RobStride通信协议](https://github.com/RobStride/Product_Information/tree/main)中私有 CAN `0x02` 扩展 ID 的原始故障掩码（`bit 16`～`bit 21`）|-|6|
    |06|`motor[i].state`|电机运行状态|`0x0`为复位、`0x1`为标定、`0x2`为运行|-|2|
    |07|`motor[i].valid`|电机反馈有效性|上行电机有效性掩码的 `bit i` 对应电机编号 `i`。`1` 表示反馈有效且本帧携带该电机数据，`0` 表示本帧省略该电机|-|1|

- 电源板信息：字段 `board`

    |代号|数据名称|含义|内容|单位|大小 (bit)|
    |:---:|:---:|:---:|:---:|:---:|:---:|
    |08|`board.input_voltage`|板端输入电压|`0x01`～`0xFE` 线性对应 `MIN_VBUS`～`MAX_VBUS`|$\mathrm{V}$|8 (uint8)|
    |09|`board.motor_voltage`|电机母线电压（VMBUS）|`0x01`～`0xFE` 线性对应 `MIN_VMBUS`～`MAX_VMBUS`|$\mathrm{V}$|8 (uint8)|
    |10|`board.current`|板端采样电流|`0x0001`～`0xFFFE` 线性对应 `MIN_BOARD_CURRENT`～`MAX_BOARD_CURRENT`|$\mathrm{A}$|16 (uint16)|
    |11|`board.temperature`|电源板温度|`0x01`～`0xFE` 线性对应 `MIN_BOARD_TEMP`～`MAX_BOARD_TEMP`|$\mathrm{^\circ C}$|8 (uint8)|
    |12|`board.error`|电源板故障码|`0x0000` 表示未报告电源板故障，具体含义见[电源板使用说明](https://github.com/RobStride/Product_Information/tree/main)中 CAN 类型 `0x03` 的原始故障掩码（`0x7FFF` 掩码），|-|16 (uint16)|
    |13|`board.state`|供电状态|`bit 0` 12 V、`bit 1` 预充电（softStart）、`bit 2` 电机母线（VMBUS）、`bit 3` 24 V，各位 `1` 表示开启，`0` 表示关闭|-|4|
    |14|`board.valid`|电源板反馈有效性|`0x1` 表示反馈正常、`0x0` 表示反馈异常|-|1|


- 电池 BMS 信息：字段 `battery`

    |代号|数据名称|含义|内容|单位|大小 (bit)|
    |:---:|:---:|:---:|:---:|:---:|:---:|
    |15|`battery.voltage`|整包电压|`0x01`～`0xFE` 线性对应 `MIN_VB`～`MAX_VB`|$\mathrm{V}$|8 (uint8)|
    |16|`battery.current`|充放电电流|`0x0001`～`0xFFFE` 线性对应 `MIN_BAT_CURRENT`～`MAX_BAT_CURRENT`；充电为正，放电为负|$\mathrm{A}$|16 (uint16)|
    |17|`battery.soc`|剩余电量|`0x00`～`0x64` 对应 0～100%|%|8 (uint8)|
    |18|`battery.temperature`|最高有效探头温度|`0x01`～`0xFE` 线性对应 `MIN_BAT_TEMP`～`MAX_BAT_TEMP`|$\mathrm{^\circ C}$|8 (uint8)|
    |19|`battery.protection`|BMS 保护码（故障码）|`0x0000` 表示未报告保护，具体含义见[嘉佰达 CAN 通讯协议定义](https://github.com/pico-humanoid/pico-electronics/tree/main/datasheet)中 BMS CAN `0x102` 的原始保护掩码。|-|16 (uint16)|
    |20|`battery.valid`|BMS 反馈有效性|`0x1` 表示反馈正常，`0x0` 表示反馈异常|-|1|

- 遥控器摇杆数据信息（字段 `remote`）

    |代号|数据名称|含义|内容|单位|大小 (bit)|
    |:---:|:---:|:---:|:---:|:---:|:---:|
    |21|`remote.ch1`|摇杆通道 1|`-100`～`+100` 的整数百分比|%|8 (int8)|
    |22|`remote.ch2`|摇杆通道 2|`-100`～`+100` 的整数百分比|%|8 (int8)|
    |23|`remote.ch3`|摇杆通道 3|`-100`～`+100` 的整数百分比|%|8 (int8)|
    |24|`remote.ch4`|摇杆通道 4|`-100`～`+100` 的整数百分比|%|8 (int8)|
    |25|`remote.valid`|遥控反馈有效性|`0x1` 表示已收到有效的四通道数据且尚未超时，`0x0` 表示尚未收到有效数据、反馈超时或接收机报告失联|-|1|

    > 四个通道均按有符号补码直接编码。`0x9C`、`0x00`、`0x64` 分别表示 `-100%`、中位 `0%`、`+100%`。

> - 以上各项内容，仅当相应 `.valid = 0x1` 时才有效。
> - `MIN/MAX_POSITION` 等量程参数通过统一的外部 `.yaml` 模版传入；
> - 使用 `MIN/MAX` 线性映射的字段按位宽定义保留码。8 位字段的 `0x00` 表示低于量程，`0xFF` 表示高于量程；16 位字段的 `0x0000` 表示低于量程，`0xFFFF` 表示高于量程。
> - 设量程下限为 $P_{\min}$，上限为 $P_{\max}$，编码位数为 $n$（8 或 16），量程内编码 $d$ 的解码公式为 $$\mathrm{Value} = P_{\min} + (d-1)\cdot\dfrac{P_{\max}-P_{\min}}{2^n-3},\quad d\in\{1,\ldots,2^n-2\}.$$

#### 默认量程参数列表

当无外部 `.yaml` 文件传入时，使用下表参数

|数据字段|下限参数|默认下限|上限参数|默认上限|单位|
|:---:|:---:|:---:|:---:|:---:|:---:|
|`motor[i].position`|`MIN_POSITION`|-12.57|`MAX_POSITION`|12.57|rad|
|`motor[i].speed`|`MIN_SPEED`|-35|`MAX_SPEED`|35|rad/s|
|`motor[i].torque`|`MIN_TORQUE`|-50|`MAX_TORQUE`|50|N·m|
|`motor[i].temperature`|`MIN_MOTOR_TEMP`|-30|`MAX_MOTOR_TEMP`|225|℃|
|`board.input_voltage`|`MIN_VBUS`|20|`MAX_VBUS`|65|V|
|`board.motor_voltage`|`MIN_VMBUS`|0|`MAX_VMBUS`|75|V|
|`board.current`|`MIN_BOARD_CURRENT`|0|`MAX_BOARD_CURRENT`|50|A|
|`board.temperature`|`MIN_BOARD_TEMP`|-30|`MAX_BOARD_TEMP`|225|℃|
|`battery.voltage`|`MIN_VB`|0|`MAX_VB`|75|V|
|`battery.current`|`MIN_BAT_CURRENT`|-50|`MAX_BAT_CURRENT`|50|A|
|`battery.temperature`|`MIN_BAT_TEMP`|-30|`MAX_BAT_TEMP`|225|℃|

#### 上行载荷布局（应用层）

- 多字节数据采用大端格式，发送时先发送高位字节。
- `N` 为电机有效性掩码中置 `1` （其位置与编号对应）的位数，即有效电机数量；载荷总长度为 `L = 23 + 8 × N` 字节。

|字节偏移|字节数|数据代号|字段或说明|
|:---|---:|:---:|:---|
|`0～3`|4|`07`|大端 `uint32` 电机有效性掩码，`bit 0` 位于偏移 `3` 字节|
|`4`|1|`08`|`board.input_voltage`|
|`5`|1|`09`|`board.motor_voltage`|
|`6～7`|2|`10`|`board.current`|
|`8`|1|`11`|`board.temperature`|
|`9～10`|2|`12`|`board.error`|
|`11`|1|`15`|`battery.voltage`|
|`12～13`|2|`16`|`battery.current`|
|`14`|1|`17`|`battery.soc`|
|`15`|1|`18`|`battery.temperature`|
|`16～17`|2|`19`|`battery.protection`|
|`18`|1|`21`|`remote.ch1`|
|`19`|1|`22`|`remote.ch2`|
|`20`|1|`23`|`remote.ch3`|
|`21`|1|`24`|`remote.ch4`|
|`22`|1|`13/14/20/25`|`bit 7～4` 为 `board.state`，`bit 3～1` 依次为 `board.valid`、`battery.valid`、`remote.valid`，`bit 0` 保留|
|`23～L−1`|`8 × N`|`01～06`|掩码中置位的电机反馈数据，每台 8 字节|

- 本帧第 `j` 条电机记录从偏移 `23 + 8 × j` 开始，`j` 从 `0` 起按本帧的记录顺序计数。以下偏移相对于该记录的起始位置：

|记录内偏移|字节数|数据代号|字段|
|:---|---:|:---:|:---|
|`0～1`|2|`01`|`motor[i].position`|
|`2～3`|2|`02`|`motor[i].speed`|
|`4～5`|2|`03`|`motor[i].torque`|
|`6`|1|`04`|`motor[i].temperature`|
|`7`|1|`05/06`|`bit 7～2` 为 `motor[i].error`，`bit 1～0` 为 `motor[i].state`|

#### 帧格式（数据链路层）

- 对应用层数据进行 [TinyFrame](https://github.com/MightyPork/TinyFrame) 封装，按大端格式通信。

- TinyFrame 设置：`TF_USE_SOF_BYTE = 1` `TF_ID_BYTES = 2` `TF_LEN_BYTES = 2` `TF_TYPE_BYTES = 1`，校验类型 `TF_CKSUM_CRC32`（CRC-32/ISO-HDLC）。

|帧内字节偏移|字节数|字段|说明|
|:---|---:|:---|:---|
|`0`|1|`SOF`|帧起始字节，固定为 `0x01`|
|`1～2`|2|`ID`|TinyFrame 帧 ID，由发送端给定|
|`3～4`|2|`LEN`|实际载荷长度 `L = 23 + 8 × N`|
|`5`|1|`TYPE`|数据上行类型为 `0x01`|
|`6～9`|4|`HEAD_CKSUM`|帧头 `0～5`（`SOF` 至 `TYPE`）CRC-32 校验码|
|`10～L+9`|`L`|`DATA`|符合上行载荷布局的数据字节|
|`L+10～L+13`|4|`DATA_CKSUM`|`DATA` 数据段载荷 CRC-32 校验码|

接收端校验帧头和数据段载荷的 CRC-32，并核对 `LEN` 是否等于 `23 + 8 × N`。

### 下行协议

#### 数据内容

- MIT 指令：字段 `controller[i]`（i=0,1,...,31）
    |代号|数据名称|含义|内容|单位|大小 (bit)|
    |:---:|:---:|:---:|:---:|:---:|:---:|
    |01|`controller[i].valid`|本帧有效电机掩码|下行指令掩码的 `bit i` 对应电机编号 `i`，`1` 表示本帧携带该电机编号的指令，`0` 表示省略|-|1|
    |02|`controller[i].K_p`|比例系数（刚度）|`0x0000`～`0xFFFF` 线性对应 `MIN_KP`～`MAX_KP`|$\mathrm{N\cdot m/rad}$|16 (uint16)|
    |03|`controller[i].K_d`|微分系数（阻尼）|`0x0000`～`0xFFFF` 线性对应 `MIN_KD`～`MAX_KD`|$\mathrm{N\cdot m\cdot s/rad}$|16 (uint16)|
    |04|`controller[i].q_r`|参考位置|`0x0000`～`0xFFFF` 线性对应 `MIN_QR`～`MAX_QR`|$\mathrm{rad}$|16 (uint16)|
    |05|`controller[i].dq_r`|参考速度|`0x0000`～`0xFFFF` 线性对应 `MIN_DQR`～`MAX_DQR`|$\mathrm{rad/s}$|16 (uint16)|
    |06|`controller[i].tau_ff`|前馈力矩|`0x0000`～`0xFFFF` 线性对应 `MIN_TAU_FF`～`MAX_TAU_FF`|$\mathrm{N\cdot m}$|16 (uint16)|

> - 5个指令参数均使用 `0x0000`～`0xFFFF` 进行线性量化，分别以下限和上限作为端点。
> - 设范围下限为 $P_{\min}$，上限为 $P_{\max}$，编码为 $d$，则其对应的物理量为 $$\mathrm{Value} = P_{\min} + d\cdot\dfrac{P_{\max}-P_{\min}}{2^{16}-1},\quad d\in\{0,\ldots,2^{16}-1\}.$$

#### 默认范围参数列表

当无外部 .yaml 文件传入时，使用下表参数

|数据字段|下限参数|默认下限|上限参数|默认上限|单位|
|:---:|:---:|:---:|:---:|:---:|:---:|
|`controller[i].K_p`|`MIN_KP`|0|`MAX_KP`|500|N·m/rad|
|`controller[i].K_d`|`MIN_KD`|0|`MAX_KD`|5|N·m·s/rad|
|`controller[i].q_r`|`MIN_QR`|−12.57|`MAX_QR`|12.57|rad|
|`controller[i].dq_r`|`MIN_DQR`|−13|`MAX_DQR`|13|rad/s|
|`controller[i].tau_ff`|`MIN_TAU_FF`|−14|`MAX_TAU_FF`|14|N·m|

#### 下行载荷布局（应用层）

- 多字节数据采用大端格式。
- `N` 为下行指令掩码中置 `1` 的位数，载荷长度为 `L = 4 + 10 × N` 字节。

|字节偏移|字节数|数据代号|字段或说明|
|:---|---:|:---:|:---|
|`0～3`|4|`01`|由 32 个 `controller[i].valid` 指令掩码，`bit 0` 位于偏移 `3` 字节（大端格式）|
|`4～L−1`|`10 × N`|`02～06`|掩码中置 `1` 的电机对应的指令数据，每台 10 字节|

本帧第 `j` 组指令从偏移 `4 + 10 × j` 开始，`j` 从 `0` 起按本帧的指令顺序计数。以下偏移相对于该记录的起始位置。

|记录内偏移|字节数|数据代号|字段|
|:---|---:|:---:|:---|
|`0～1`|2|`02`|`controller[i].K_p`|
|`2～3`|2|`03`|`controller[i].K_d`|
|`4～5`|2|`04`|`controller[i].q_r`|
|`6～7`|2|`05`|`controller[i].dq_r`|
|`8～9`|2|`06`|`controller[i].tau_ff`|

#### 帧格式（数据链路层）

- 沿用上行的 TinyFrame 配置和大端格式。
- MCU 校验帧头和载荷的 CRC-32，并核对 `LEN` 是否等于 `4 + 10 × N`。

|帧内字节偏移|字节数|字段|说明|
|:---|---:|:---|:---|
|`0`|1|`SOF`|帧起始字节，固定为 `0x01`|
|`1～2`|2|`ID`|TinyFrame 帧 ID，由发送端给定|
|`3～4`|2|`LEN`|实际载荷长度 `L = 4 + 10 × N`|
|`5`|1|`TYPE`|数据上行类型为 `0x02`|
|`6～9`|4|`HEAD_CKSUM`|帧头 `0～5`（`SOF` 至 `TYPE`）CRC-32 校验码|
|`10～L+9`|`L`|`DATA`|符合下行载荷布局的数据字节|
|`L+10～L+13`|4|`DATA_CKSUM`|`DATA` 数据段载荷 CRC-32 校验码|

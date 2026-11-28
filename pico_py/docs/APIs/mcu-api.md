## `mcu` 包

### 协议定义

#### 上行协议

- **数据内容**
    - 电机信息：字段 `motor[i]`
        |序号|数据名称|含义|内容|单位|大小 (bit)|
        |:---:|:---:|:---:|:---:|:---:|:---:|
        |1|`motor[i].position`|电机位置反馈|`0x0000`表示 `MIN_POSITION` rad、`0xFFFF`表示 `MAX_POSITION` rad|$\mathrm{rad}$|16 (uint16)|
        |2|`motor[i].speed`|电机速度反馈|`0x0000`表示 `MIN_SPEED` rad/s、`0xFFFF`表示 `MAX_SPEED` rad/s|$\mathrm{rad/s}$|16 (uint16)|
        |3|`motor[i].torque`|电机力矩反馈|`0x0000`表示 `MIN_TORQUE` Nm、`0xFFFF`表示 `MAX_TORQUE` Nm|$\mathrm{N\cdot m}$|16 (uint16)|
        |4|`motor[i].temperature`|电机温度|`0x00`表示 `MIN_TEMPERATURE` ℃，`0xFF`表示 `MAX_TEMPERATURE` ℃|$\mathrm{^\circ C}$|8 (uint8)|
        |5|`motor[i].state`|电机运行状态|`0x0`为复位、`0x1`为标定、`0x2`为运行|-|2|
        |6|`motor[i].error`|电机错误信息|`bit 0` 欠压故障、`bit 1` 驱动故障、`bit 2` 过温、`bit 3` 磁编码器故障、`bit 4` 堵转过载、`bit 5` 未标定，均为0时电机正常（详见 [RobStride通信协议](https://github.com/RobStride/Product_Information/tree/main)）|-|6|
        |7|`motor[i].feedback_valid`|电机反馈状态|`0x1`为反馈正常、`0x0`为反馈异常|-|1|
        > 其中 `MIN/MAX_POSITION` 等参数通过统一的外部 `.yaml` 模版传入；
        > 以 `MIN/MAX_POSITION` （$P_{\min}$、$P_{\max}$）为例，若此时收到的数据为 $d$，那么真实的物理值应为 $$\mathrm{Value} = P_{\min} + d\cdot\dfrac{P_{\max}- P_{\min}}{2^{16}-1},\quad d\in\mathbb{I}_{[0,2^{16}-1]}.$$

#### 下行协议
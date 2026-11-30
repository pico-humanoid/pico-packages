# 虚拟 MCU

在浏览器中编辑 MCU 上行遥测，通过 Linux 伪串口（PTY）发送 `TYPE = 0x01` 的 TinyFrame 遥测，并接收 `TYPE = 0x02` 的 MIT 指令。工具只使用 Python 标准库，帧和载荷布局见 [MCU 协议](../../pico_py/docs/APIs/mcu-api.md)。

可用 [Python SDK 示例](../../pico_py/docs/quick_start.md#示例程序)直接验证串口，也可以用 [ROS 2 MCU 节点](../../pico_ws/docs/pico_ros2/Nodes.md#用虚拟-mcu-验证)验证话题与串口的转发。

[项目文档索引](../../README.md#文档关系树)

## 在 Jetson 上使用

在 Jetson 的仓库根目录运行：

```bash
python3 pico_tools/virtual_mcu/virtual_mcu.py
```

在 Windows 和 Jetson 的浏览器里打开终端打印的 `Panel:` 地址，即可共用一个虚拟串口，同步查看发送计数和接收结果。程序启动时自动选择网络 IPv4 地址。找不到可用地址时，会在 `http://127.0.0.1:8765` 启动，只能在 Jetson 上访问。面板可直接操作虚拟串口，请在可信的局域网使用。

若有多个网卡，可以用 `--bind <Jetson 的 IPv4 地址>` 指定监听地址。若只想在 Jetson 本机使用，传入 `--bind 127.0.0.1`。

已有面板正常运行时，直接打开它的地址即可。若启动提示 `Address already in use`，先访问该地址确认是不是已运行的虚拟 MCU。需要切换到新进程时，先关闭旧进程，再运行启动命令。

### 创建串口

在面板中填写别名（默认 `virtual-mcu`）并点击「创建串口」。复制页面中标为「传给 SDK 的串口路径」的绝对路径。在 Jetson 的另一个终端运行 SDK 示例，例如：

```bash
python3 pico_py/examples/read_mcu.py /home/jetson/.cache/pico/virtual-mcu --baudrate 921600
```

尽快在面板点击「连续发送」。示例等待有效帧超时后会退出，重新运行即可。伪串口用于联调字节流和解码。实际传输节奏由面板中设置的发送频率控制。

若要手动发送一帧，可先启动一个等待时间更长的读取：

```bash
python3 - <<'PY'
from pico_py.mcu import Mcu

with Mcu('/home/jetson/.cache/pico/virtual-mcu', 921600) as mcu:
    print(mcu.read_data(timeout=60))
PY
```

再点击「发送单帧」。默认只有电机 0 和 31 有效，载荷开头的 4 字节应显示 `80 00 00 01`，载荷长度为 39 字节。偏移 4～22 固定存放电源板、BMS 和遥控器数据，电机反馈从偏移 23 开始。切换电机的反馈有效性可以调整本帧携带的记录。

点击「关闭串口」会停止发送、释放 PTY 并移除别名。重新创建同名串口后，可以继续使用同一个路径，SDK 需重新打开连接。重新创建时会自动回收指向已消失 PTY 的同名链接。如果该串口仍在使用，先关闭原实例或改用其他别名。

## 验证 MIT 指令接收

创建串口后，在仓库根目录运行写入示例。将示例中的串口路径替换为面板显示的实际路径。

```bash
python3 pico_py/examples/write_mcu.py 0 0 0 0 0 0.1 --port /home/jetson/.cache/pico/virtual-mcu --baudrate 921600
```

「MIT 指令接收」面板会显示接收计数，以及最近一帧的 ID、接收时间、电机掩码和五项 MIT 参数。展开「原始帧」可查看十六进制字节。接收与遥测发送独立，创建串口后即可测试。重新创建串口时计数和最近一帧会重置。

解码使用 SDK 默认 MIT 范围，显示值可能有量化误差。模拟器校验 CRC 和电机掩码对应的载荷长度，接收指令后只更新接收面板。

## 编辑和预览

- 用滑条或数字输入框调节物理量。选择「低于量程」或「高于量程」可直接生成超量程保留码。
- 故障与保护的每一位可以单独切换。点击字段时，右侧显示其原始编码和对应载荷字节。
- 面板按协议默认量程编码。用 SDK 联调时使用相同量程。
- 「帧已发送」统计已写入伪串口的帧数。持续读取时可在面板暂停和恢复发送。

在 Windows 上可以仅运行面板，检查编辑与编码效果：

```powershell
python pico_tools/virtual_mcu/virtual_mcu.py --preview
```

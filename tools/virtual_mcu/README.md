# 虚拟 MCU

在浏览器中编辑 MCU 上行遥测，通过 Linux 伪串口（PTY）发送 TinyFrame。工具只使用 Python 标准库，编码布局见 [MCU 上行协议](../../pico_py/docs/APIs/mcu-api.md#上行协议)。

## 在 Jetson 上使用

在仓库根目录运行：

```bash
python3 tools/virtual_mcu/virtual_mcu.py
```

程序会打印面板地址（默认 `http://127.0.0.1:8765`）。保持程序运行。

如果浏览器在另一台电脑上，可在那台电脑上建立 SSH 转发。将 `JETSON_HOST` 替换为 Jetson 的 IP 或主机名：

```bash
ssh -N -L 8765:127.0.0.1:8765 jetson@JETSON_HOST
```

在浏览器打开 `http://127.0.0.1:8765`。填写别名（默认 `virtual-mcu`）并点击「创建串口」。复制页面中标为「传给 SDK 的串口路径」的绝对路径。在 Jetson 的另一个终端运行 SDK 示例，例如：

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

再点击「发送单帧」。默认只有电机 0 和 31 有效，载荷偏移 256～259 应显示 `80 00 00 01`。

点击「关闭串口」会停止发送、释放 PTY 并移除别名。重新创建同名串口后，可以继续使用同一个路径，SDK 需重新打开连接。已有同名路径时，请换一个别名。

## 编辑和预览

- 用滑条或数字输入框调节物理量。选择「低于量程」或「高于量程」可直接生成超量程保留码。
- 故障与保护的每一位可以单独切换。点击字段时，右侧显示其原始编码和对应载荷字节。
- 面板按协议默认量程编码。用 SDK 联调时使用相同量程。
- 「帧已发送」统计已写入伪串口的帧数。持续读取时可在面板暂停和恢复发送。

在 Windows 上可以仅运行面板，检查编辑与编码效果：

```powershell
python tools/virtual_mcu/virtual_mcu.py --preview
```

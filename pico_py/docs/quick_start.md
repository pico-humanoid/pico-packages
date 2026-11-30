# 快速开始

## SDK 安装

1. 获取 PICO-Humanoid 完整软件包：
    ```bash
    git clone https://github.com/pico-humanoid/pico-packages.git
    ```

2. 其中 `pico_py` 即为 Python SDK：
    ```bash
    cd pico-packages/pico_py
    ```

3. 执行安装：
    ```bash
    python -m pip install --user -v .
    ```

4. 安装完成后测试：
    ```bash
    python3 -c "import pico_py, serial, yaml; print('OK')"
    ```
    输出 `OK` 即说明 `pico_py` 库已完成安装。

## API 导航

|包|主要功能|API 参考|
|:---:|:---:|:---:|
|`imu`|惯导传感器的连接、读取与指令发送|[imu-APIs](./APIs/imu-api.md#imu-模块)|
|`mcu`|下位机上行遥测读取与 MIT 指令发送|[mcu-APIs](./APIs/mcu-api.md#api-说明)|

## 示例程序

`examples/` 下提供了示例程序，供用户快速预览效果。

- 读取 IMU ：
    - 确保硬件设备已正确连接
    - 在 `pico-packages/pico_py` 目录下运行示例程序：
      ```bash
      python3 examples/read_imu.py /dev/ttyUSB0 --baudrate 9600 --print-hz 5
      ```

- 设置 IMU ：
    - 确保硬件设备已正确连接
    - 在 `pico-packages/pico_py` 目录下运行示例程序：
      ```bash
      python3 examples/write_imu_baudrate.py /dev/ttyUSB0 \
      --current-baudrate 9600 --baudrate 115200
      ```

- 读取 MCU
    - 连接 MCU，并确认串口名和固件波特率。在 `pico-packages/pico_py` 目录下运行：

      ```bash
      python3 examples/read_mcu.py /dev/ttyUSB1 --baudrate 921600
      ```

    - 也可以通过 `--ranges-file` 直接加载 [pico_ranges.yaml](../examples/pico_ranges.yaml)。这个模板包含上行量程和 MIT 下行范围。可以复制模板，按固件配置覆盖相应参数。

      ```bash
      python3 examples/read_mcu.py /dev/ttyUSB1 --baudrate 921600 \
          --ranges-file examples/pico_ranges.yaml
      ```

- 写入 MCU
    - 将待测电机固定在台架上，确认串口未被读取示例或 ROS 2 节点占用。
    - 在 `pico-packages/pico_py` 目录下运行，位置参数依次为 `motor_id k_p k_d q_r dq_r tau_ff`。电机编号（0～31）必填，之后5项可从末尾省略，默认值为 `0.0`。若只设置靠后的参数，前面各项需显式填 `0`。

      ```bash
      python3 examples/write_mcu.py 0 0 0 0 0 0.1 --port /dev/ttyUSB1 --baudrate 921600
      ```

    - 示例只发送一帧 MIT 指令。上面的命令给电机 0 发送 `+0.1 N·m` 的前馈力矩，其余 MIT 参数为 `0.0`。
    - 若自定义参数范围，需使用路径参数，例如 `--ranges-file examples/pico_ranges.yaml` （注意确保文件中的范围与 MCU 侧配置一致。

- 使用虚拟 MCU
    - 在 Jetson 的 `pico-packages/pico_py` 目录启动模拟器。将示例 IP 换成 Jetson 当前的 IP，然后在电脑浏览器访问 `http://10.106.20.178:8765`。

      ```bash
      python3 ../pico_tools/virtual_mcu/virtual_mcu.py --bind 10.106.20.178
      ```

    - 若面板已经运行，直接访问同一个 IP 和端口。在网页点击「创建串口」，复制 **「传给 SDK 的串口路径」**，再点击「连续发送」。
    - 在 Jetson 的另一个终端进入同一目录，运行读取示例。将下面的路径替换成网页上复制的值。

      ```bash
      python3 examples/read_mcu.py /home/jetson/.cache/pico/virtual-mcu --baudrate 921600
      ```

    - 调整网页中的数据即可观察终端输出。写入示例也可使用同一个虚拟串口，接收结果见 [MIT 指令接收](../../pico_tools/virtual_mcu/README.md#验证-mit-指令接收)。

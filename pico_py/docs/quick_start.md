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
|`mcu`|下位机上行遥测读取|[mcu-APIs](./APIs/mcu-api.md#api-说明)|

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
      python3 examples/read_mcu.py /dev/ttyUSB0 --baudrate 921600
      ```

    - 也可以通过 `--ranges-file` 直接加载 [pico_ranges.yaml](../examples/pico_ranges.yaml)。固件使用自定义量程时，可复制模板并按固件配置修改。

      ```bash
      python3 examples/read_mcu.py /dev/ttyUSB0 --baudrate 921600 \
          --ranges-file examples/pico_ranges.yaml
      ```

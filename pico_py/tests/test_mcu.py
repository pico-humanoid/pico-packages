from binascii import crc32
from struct import pack, unpack_from
from unittest import TestCase
from unittest.mock import patch

from serial import SerialException
import yaml

from pico_py.mcu import Mcu, McuRanges, MitCommand, OutOfRange
from pico_py.mcu.payload import decode_payload, encode_mit_payload
from pico_py.mcu.tinyframe import TinyFrameFramer


_DEVICE_BLOCK = (
    pack(">BBHBH", 1, 0xFE, 1, 1, 0x0123)
    + pack(">BHBBH", 0xFE, 1, 77, 1, 0x00CD)
    + pack(">4bB", -100, -33, 33, 100, 0xAE)
)


def _motor(position, error=0):
    return pack(">HHHBB", position, 0, 0xFFFF, 0xFE, (error << 2) | 2)


def _frame(payload, kind):
    header = pack(">BHHB", 0x01, 0x8123, len(payload), kind)
    return header + pack(">I", crc32(header)) + payload + pack(">I", crc32(payload))


class McuTelemetryTests(TestCase):
    def test_sparse_mask_keeps_motor_numbers_and_fixed_device_offsets(self):
        payload = (
            bytes.fromhex("80 00 00 05")
            + _DEVICE_BLOCK
            + _motor(1, 1) + _motor(1000, 2) + _motor(0xFFFE, 3)
        )
        data = decode_payload(payload, frame_type=0x01)

        self.assertEqual(len(data.motor), 32)
        self.assertEqual([i for i, motor in enumerate(data.motor) if motor.valid], [0, 2, 31])
        self.assertEqual([data.motor[i].error for i in (0, 2, 31)], [1, 2, 3])
        self.assertIsNone(data.motor[1].position)
        self.assertIsNone(data.motor[1].state)
        self.assertIsNone(data.motor[1].error)
        self.assertEqual(data.motor[0].position, -12.57)
        self.assertEqual(data.motor[31].position, 12.57)
        self.assertIs(data.motor[31].speed, OutOfRange.BELOW)
        self.assertIs(data.motor[31].torque, OutOfRange.ABOVE)
        self.assertEqual(data.board.state, 0xA)
        self.assertEqual(data.board.error, 0x0123)
        self.assertEqual(data.battery.soc, 77)
        self.assertEqual(data.battery.protection, 0x00CD)
        self.assertEqual((data.remote.ch1, data.remote.ch4), (-100, 100))
        self.assertTrue(data.board.valid and data.battery.valid and data.remote.valid)

    def test_zero_mask_still_decodes_fixed_device_block(self):
        payload = bytes(4) + _DEVICE_BLOCK
        self.assertEqual(len(payload), 23)
        self.assertEqual(TinyFrameFramer().feed(_frame(payload, 0x01)), [payload])
        data = decode_payload(payload)
        self.assertFalse(any(motor.valid for motor in data.motor))
        self.assertTrue(data.battery.valid)
        self.assertEqual(data.remote.ch4, 100)

    def test_type_01_requires_masked_layout(self):
        records = _motor(1) + _motor(0xFFFE) * 31
        fixed = records + bytes.fromhex("00 00 00 01") + _DEVICE_BLOCK
        masked = bytes.fromhex("FF FF FF FF") + _DEVICE_BLOCK + records
        self.assertEqual(len(fixed), len(masked))
        batch = (
            _frame(fixed, 0x01) + _frame(bytes(4), 0x02) + _frame(masked, 0x03)
            + _frame(masked, 0x01) * 2
        )

        with self.assertRaisesRegex(ValueError, "motor mask requires"):
            decode_payload(fixed, frame_type=0x01)
        with self.assertRaisesRegex(ValueError, "unsupported telemetry frame type"):
            decode_payload(masked, frame_type=0x03)
        self.assertEqual(TinyFrameFramer().feed_frames(batch), [(0x01, masked)] * 2)

        with patch("pico_py.mcu.device.Serial") as create_serial:
            serial = create_serial.return_value
            serial.in_waiting = len(batch)
            serial.read.return_value = batch
            with Mcu("test-port", 921600) as mcu:
                masked_data = mcu.read_data()
                self.assertEqual(mcu.read_frame(), masked)
            serial.read.assert_called_once()

        self.assertEqual(sum(motor.valid for motor in masked_data.motor), 32)
        self.assertEqual(masked_data.motor[0].position, -12.57)
        self.assertEqual(masked_data.motor[31].position, 12.57)

    def test_stream_recovers_after_bad_crc_and_invalid_mask_length(self):
        payload = bytes(4) + _DEVICE_BLOCK
        wrong_mask = bytes.fromhex("00 00 00 01") + _DEVICE_BLOCK
        good = _frame(payload, 0x01)
        bad_crc = good[:-1] + bytes([good[-1] ^ 1])
        framer = TinyFrameFramer()

        with self.assertRaisesRegex(ValueError, "motor mask requires"):
            decode_payload(wrong_mask, frame_type=0x01)
        self.assertEqual(framer.feed(b"\x00\xff" + bad_crc + _frame(wrong_mask, 0x01) + good[:12]), [])
        self.assertEqual(framer.feed(good[12:]), [payload])


class McuMitCommandTests(TestCase):
    def test_masks_and_quantizes_valid_commands_in_motor_order(self):
        controller = {
            31: MitCommand(500, 5, 12.57, 13, 14, valid=True),
            7: MitCommand(k_p=float("nan")),
            0: MitCommand(0, 0, -12.57, -13, -14, valid=True),
        }

        payload = encode_mit_payload(controller)

        self.assertEqual(payload, bytes.fromhex("80 00 00 01") + bytes(10) + b"\xff" * 10)
        self.assertEqual(encode_mit_payload({7: controller[7]}), bytes(4))

    def test_rejects_invalid_number_and_out_of_range_values(self):
        for number, command in (
            (32, MitCommand(valid=True)),
            (0, MitCommand(k_p=501, valid=True)),
            (0, MitCommand(dq_r=float("nan"), valid=True)),
            (0, MitCommand(tau_ff=float("inf"), valid=True)),
        ):
            with self.subTest(number=number, command=command):
                with self.assertRaises(ValueError):
                    encode_mit_payload({number: command})

    def test_yaml_overrides_telemetry_and_commands_on_the_same_mcu(self):
        config = yaml.safe_load("mcu_ranges: {MAX_POSITION: 16, MAX_KP: 700, MAX_TAU_FF: 20}")
        ranges = McuRanges.from_mapping(config["mcu_ranges"])
        self.assertEqual((ranges.MIN_POSITION, ranges.MAX_KD, ranges.MAX_DQR), (-12.57, 5, 13))
        payload = bytes.fromhex("80 00 00 00") + _DEVICE_BLOCK + _motor(0xFFFE)
        uplink = _frame(payload, 0x01)
        command = MitCommand(k_p=700, k_d=5, dq_r=13, tau_ff=20, valid=True)

        with self.assertRaises(ValueError):
            encode_mit_payload({31: command})
        with patch("pico_py.mcu.device.Serial") as create_serial:
            serial = create_serial.return_value
            serial.in_waiting = len(uplink)
            serial.read.return_value = uplink
            serial.write.side_effect = len
            with Mcu("test-port", 921600, ranges=ranges) as mcu:
                self.assertEqual(mcu.read_data().motor[31].position, 16)
                mcu.write_commands({31: command, 0: command})

        frame = serial.write.call_args.args[0]
        record = bytes.fromhex("FF FF FF FF 80 00 FF FF FF FF")
        self.assertEqual(frame[10:-4], bytes.fromhex("80 00 00 01") + record * 2)

    def test_writes_complete_tinyframe_and_reports_short_writes(self):
        controller = {0: MitCommand(valid=True)}
        mcu = Mcu("test-port", 921600)
        with self.assertRaisesRegex(RuntimeError, "connect"):
            mcu.write_commands(controller)

        with patch("pico_py.mcu.device.Serial") as create_serial:
            serial = create_serial.return_value
            serial.write.side_effect = len
            with mcu:
                with self.assertRaises(ValueError):
                    mcu.write_commands({0: MitCommand(k_d=100, valid=True)})
                serial.write.assert_not_called()
                mcu.write_commands(controller)
                mcu.write_commands(controller)
                first, second = (call.args[0] for call in serial.write.call_args_list)
                payload = bytes.fromhex("00 00 00 01 00 00 00 00 80 00 80 00 80 00")
                self.assertEqual(unpack_from(">H", first, 1)[0], 0)
                self.assertEqual(unpack_from(">H", second, 1)[0], 1)
                self.assertEqual(first[10:-4], payload)
                for frame in (first, second):
                    frame_id = unpack_from(">H", frame, 1)[0]
                    header = pack(">BHHB", 1, frame_id, 14, 2)
                    self.assertEqual(frame, header + pack(">I", crc32(header))
                                     + payload + pack(">I", crc32(payload)))
                serial.write.side_effect = None
                serial.write.return_value = 1
                with self.assertRaisesRegex(SerialException, "wrote 1 of 28 bytes"):
                    mcu.write_commands(controller)

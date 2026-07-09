import time
import socket
import struct
import threading
import ipaddress

import cv2

GVCP_MAGIC = 0x42

CMD_DISCOVERY = 0x0002
ACK_DISCOVERY = 0x0003
CMD_READREG = 0x0080
ACK_READREG = 0x0081
CMD_WRITEREG = 0x0082
ACK_WRITEREG = 0x0083
CMD_READMEM = 0x0084
ACK_READMEM = 0x0085
CMD_WRITEMEM = 0x0086
ACK_WRITEMEM = 0x0087

REG_SCP_HOST_PORT = 0x0D00
REG_SCPS_PACKET_SIZE = 0x0D04
REG_SCDA = 0x0D18
REG_ACQUISITION_START = 0x00030000
REG_ACQUISITION_STOP = 0x00030004

GVSP_HEADER_SIZE = 8

GVSP_CONTENT_LEADER = 1
GVSP_CONTENT_TRAILER = 2
GVSP_CONTENT_PAYLOAD = 3

GVSP_PAYLOAD_IMAGE = 0x0001
PIXEL_FORMAT_RGB8 = 0x02180014


def _ip_to_int(text):
    try:
        return int(ipaddress.IPv4Address(text))
    except Exception:
        return 0


def _int_to_ip(value):
    return str(ipaddress.IPv4Address(value & 0xFFFFFFFF))


def _put_string(buf, offset, text, size):
    encoded = text.encode("utf-8")[:size - 1]
    buf[offset:offset + len(encoded)] = encoded


def build_discovery_ack_payload(manufacturer="RTSP-emu", model="GigE Vision Emulator"):
    buf = bytearray(0xF8)
    struct.pack_into("!I", buf, 0x0000, 0x00010002)
    struct.pack_into("!I", buf, 0x0004, 0x80000000)
    struct.pack_into("!I", buf, 0x0008, 0x0000000A)
    struct.pack_into("!I", buf, 0x000C, 0x47000001)
    struct.pack_into("!I", buf, 0x0010, 0x00000007)
    struct.pack_into("!I", buf, 0x0014, 0x00000004)
    struct.pack_into("!I", buf, 0x0024, 0x7F000001)
    struct.pack_into("!I", buf, 0x0034, 0xFFFFFF00)
    _put_string(buf, 0x0048, manufacturer, 32)
    _put_string(buf, 0x0068, model, 32)
    _put_string(buf, 0x0088, "1.0", 32)
    _put_string(buf, 0x00D8, "0001", 16)
    _put_string(buf, 0x00E8, "rtsp-emu", 16)
    return bytes(buf)


def gvsp_header(status, block_id, content_type, packet_id):
    return struct.pack("!HH", status, block_id) + bytes([content_type]) + packet_id.to_bytes(3, "big")


def gvsp_image_leader(pixel_format, width, height):
    now = int(time.time() * 1e6)
    return struct.pack(
        "!HHIIIIIIIHH",
        0,
        GVSP_PAYLOAD_IMAGE,
        (now >> 32) & 0xFFFFFFFF,
        now & 0xFFFFFFFF,
        pixel_format,
        width,
        height,
        0,
        0,
        0,
        0,
    )


def gvsp_image_trailer(height):
    return struct.pack("!H", 0)


class GigEVisionServer:
    CONFIG_PREFIX = "gige"
    LOG_TAG = "GIGE"

    def __init__(self, streamer):
        self.streamer = streamer
        self.config = streamer.config
        p = self.CONFIG_PREFIX
        self.port = self.config.get(f"{p}_port", 3956)
        self.packet_size = max(576, self.config.get(f"{p}_packet_size", 1444))

        self.running = True
        self.gvcp_sock = None
        self.gvcp_thread = None

        self.registers = {
            0x0000: 0x00010002,
            0x0004: 0x80000000,
            REG_SCP_HOST_PORT: 0,
            REG_SCPS_PACKET_SIZE: self.packet_size,
            REG_SCDA: 0,
        }

        self.stream_lock = threading.Lock()
        self.stream_stop = None
        self.stream_thread = None
        self.streaming = False

        self._rgb_seq = -1
        self._rgb = None
        self._rgb_shape = (0, 0)

    def start(self):
        self.gvcp_thread = threading.Thread(target=self._run_gvcp, daemon=True)
        self.gvcp_thread.start()

        host = self.config.get(f"{self.CONFIG_PREFIX}_stream_host", "")
        port = self.config.get(f"{self.CONFIG_PREFIX}_stream_port", 0)
        if host and port:
            self.start_stream(host, int(port))
            print(f"[{self.LOG_TAG}] Streaming to configured target {host}:{port}")

    def stop(self):
        self.running = False
        self.stop_stream()
        if self.gvcp_sock is not None:
            try:
                self.gvcp_sock.close()
            except Exception:
                pass
        self.gvcp_sock = None

    def _run_gvcp(self):
        self.gvcp_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.gvcp_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            self.gvcp_sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        except Exception:
            pass
        try:
            self.gvcp_sock.bind(("", self.port))
            print(f"[{self.LOG_TAG}] GVCP control server on udp://0.0.0.0:{self.port}")
        except Exception as e:
            print(f"[{self.LOG_TAG}] Could not bind GVCP port {self.port}: {e}")
            return

        while self.running:
            try:
                self.gvcp_sock.settimeout(1.0)
                data, addr = self.gvcp_sock.recvfrom(2048)
            except socket.timeout:
                continue
            except Exception:
                break
            try:
                self._handle_gvcp(data, addr)
            except Exception as e:
                print(f"[{self.LOG_TAG}] GVCP handler error: {e}")

    def _handle_gvcp(self, data, addr):
        if len(data) < 8 or data[0] != GVCP_MAGIC:
            return
        command = int.from_bytes(data[2:4], "big")
        length = int.from_bytes(data[4:6], "big")
        req_id = int.from_bytes(data[6:8], "big")
        payload = data[8:8 + length]

        if command == CMD_DISCOVERY:
            self._send_ack(addr, ACK_DISCOVERY, req_id, self._discovery_payload())
        elif command == CMD_READREG:
            out = bytearray()
            for i in range(0, len(payload), 4):
                address = int.from_bytes(payload[i:i + 4], "big")
                out += struct.pack("!I", self._read_register(address) & 0xFFFFFFFF)
            self._send_ack(addr, ACK_READREG, req_id, bytes(out))
        elif command == CMD_WRITEREG:
            written = []
            for i in range(0, len(payload) - 7, 8):
                address = int.from_bytes(payload[i:i + 4], "big")
                value = int.from_bytes(payload[i + 4:i + 8], "big")
                self.registers[address] = value
                written.append((address, value))
            self._send_ack(addr, ACK_WRITEREG, req_id, struct.pack("!HH", 0, len(written)))
            self._apply_register_writes(written)
        elif command == CMD_WRITEMEM:
            address = int.from_bytes(payload[0:4], "big") if len(payload) >= 4 else 0
            data = payload[4:]
            value = int.from_bytes(data[:4], "big") if data else 0
            self.registers[address] = value
            self._send_ack(addr, ACK_WRITEMEM, req_id, struct.pack("!I", 0))
            self._apply_register_writes([(address, value)])
        elif command == CMD_READMEM:
            address = int.from_bytes(payload[0:4], "big") if len(payload) >= 4 else 0
            count = int.from_bytes(payload[6:8], "big") if len(payload) >= 8 else 0
            count = min(count, 4096)
            self._send_ack(addr, ACK_READMEM, req_id, struct.pack("!I", address) + self._read_mem(address, count))

    def _discovery_payload(self):
        return build_discovery_ack_payload()

    def _read_register(self, address):
        return self.registers.get(address, 0) & 0xFFFFFFFF

    def _read_mem(self, address, count):
        return bytes(count)

    def _send_ack(self, addr, ack_command, req_id, payload):
        header = struct.pack("!HHHH", 0x0000, ack_command, len(payload), req_id)
        try:
            self.gvcp_sock.sendto(header + payload, addr)
        except Exception:
            pass

    def _apply_register_writes(self, written):
        addresses = {a for a, _ in written}
        if REG_ACQUISITION_STOP in addresses:
            self.stop_stream()
            return
        if REG_ACQUISITION_START in addresses:
            if self.registers.get(REG_ACQUISITION_START):
                dest_ip = _int_to_ip(self.registers.get(REG_SCDA, 0))
                dest_port = self.registers.get(REG_SCP_HOST_PORT, 0) & 0xFFFF
                if dest_ip != "0.0.0.0" and dest_port:
                    self.start_stream(dest_ip, dest_port)
                    print(f"[{self.LOG_TAG}] Acquisition started -> {dest_ip}:{dest_port}")
            else:
                self.stop_stream()

    def start_stream(self, ip, port):
        with self.stream_lock:
            self._stop_stream_locked()
            self.stream_stop = threading.Event()
            self.stream_thread = threading.Thread(
                target=self._stream_loop, args=(ip, port, self.stream_stop), daemon=True
            )
            self.streaming = True
            self.streamer.client_connected()
            self.stream_thread.start()

    def stop_stream(self):
        with self.stream_lock:
            self._stop_stream_locked()

    def _stop_stream_locked(self):
        if self.streaming:
            self.stream_stop.set()
            if self.stream_thread:
                self.stream_thread.join(timeout=1.0)
            self.streamer.client_disconnected()
            self.streaming = False
            self.stream_thread = None

    def _rgb_bytes(self):
        seq, frame = self.streamer.snapshot()
        if frame is None:
            return None
        if seq != self._rgb_seq:
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            self._rgb = rgb.tobytes()
            self._rgb_shape = (frame.shape[0], frame.shape[1])
            self._rgb_seq = seq
        return self._rgb

    def _stream_loop(self, ip, port, stop_event):
        udp_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        block_id = 1
        packet_size = self.registers.get(REG_SCPS_PACKET_SIZE, self.packet_size)
        payload_size = max(1, packet_size - GVSP_HEADER_SIZE)

        print(f"[GVSP] Streaming thread started -> {ip}:{port} (packet_size={packet_size}, payload={payload_size})")

        while not stop_event.is_set() and self.streamer.running:
            start_time = time.time()
            fps = max(1, self.streamer.fps)
            sleep_time = 1.0 / fps

            data = self._rgb_bytes()
            if data is not None:
                h, w = self._rgb_shape
                sent = 0
                try:
                    udp_sock.sendto(
                        gvsp_header(0, block_id, GVSP_CONTENT_LEADER, 0)
                        + gvsp_image_leader(PIXEL_FORMAT_RGB8, w, h),
                        (ip, port),
                    )
                    packet_id = 1
                    for offset in range(0, len(data), payload_size):
                        chunk = data[offset:offset + payload_size]
                        packet = gvsp_header(0, block_id, GVSP_CONTENT_PAYLOAD, packet_id) + chunk
                        udp_sock.sendto(packet, (ip, port))
                        sent += len(packet)
                        packet_id += 1
                    udp_sock.sendto(
                        gvsp_header(0, block_id, GVSP_CONTENT_TRAILER, packet_id)
                        + gvsp_image_trailer(h),
                        (ip, port),
                    )
                    self.streamer.add_sent_bytes(sent)
                except Exception:
                    break

                block_id += 1
                if block_id > 0xFFFF:
                    block_id = 1

            elapsed = time.time() - start_time
            if elapsed < sleep_time:
                time.sleep(sleep_time - elapsed)

        udp_sock.close()
        print(f"[GVSP] Streaming thread -> {ip}:{port} stopped")

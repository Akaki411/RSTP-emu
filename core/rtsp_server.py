import socket
import struct
import time
import threading


class RTSPServer:
    def __init__(self, streamer):
        self.streamer = streamer
        self.port = streamer.config.get("rtsp_port", 8554)
        self.path = streamer.config.get("rtsp_path", "/")
        self.sock = None
        self.running = True

    def start(self):
        self.server_thread = threading.Thread(target=self.run_server, daemon=True)
        self.server_thread.start()

    def stop(self):
        self.running = False
        if self.sock:
            try:
                self.sock.close()
            except Exception:
                pass

    def run_server(self):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            self.sock.bind(('0.0.0.0', self.port))
            self.sock.listen(5)
            print(f"[RTSP] Server started on rtsp://localhost:{self.port}{self.path}")
        except Exception as e:
            print(f"[RTSP] Listen port error {self.port}: {e}")
            return

        while self.running:
            try:
                self.sock.settimeout(1.0)
                client_sock, client_addr = self.sock.accept()
                print(f"[RTSP] Client connected: {client_addr}")
                threading.Thread(target=self.handle_client, args=(client_sock, client_addr), daemon=True).start()
            except socket.timeout:
                continue
            except Exception:
                break

    def handle_client(self, client_sock, client_addr):
        session_id = "987654321"
        client_rtp_port = None
        transport_mode = "udp"
        rtp_channel = 0
        streaming = False
        stop_stream_event = threading.Event()
        stream_thread = None
        send_lock = threading.Lock()

        def send(data):
            with send_lock:
                client_sock.sendall(data)

        self.streamer.client_connected()

        try:
            client_sock.settimeout(1.0)
            while self.running and not stop_stream_event.is_set():
                try:
                    data = client_sock.recv(2048)
                    if not data:
                        break
                except socket.timeout:
                    continue

                request = data.decode('utf-8', errors='ignore')
                lines = request.split('\r\n')
                if not lines or not lines[0]:
                    continue

                req_line = lines[0].split()
                if len(req_line) < 3:
                    continue
                method, url, _ = req_line[0], req_line[1], req_line[2]

                cseq = "1"
                for line in lines:
                    if line.lower().startswith("cseq:"):
                        cseq = line.split(":")[1].strip()
                        break

                match method:
                    case "SETUP":
                        transport = ""
                        for line in lines:
                            if line.lower().startswith("transport:"):
                                transport = line
                                break

                        allow_tcp = self.streamer.config.get("tcp_interleaved", False)
                        if allow_tcp and "RTP/AVP/TCP" in transport:
                            transport_mode = "tcp"
                            if "interleaved=" in transport:
                                channels = transport.split("interleaved=")[1].split(";")[0].split("-")
                                rtp_channel = int(channels[0])
                            else:
                                rtp_channel = 0
                            response = (
                                f"RTSP/1.0 200 OK\r\nCSeq: {cseq}\r\n"
                                f"Transport: RTP/AVP/TCP;unicast;interleaved={rtp_channel}-{rtp_channel + 1}\r\n"
                                f"Session: {session_id}\r\n\r\n"
                            )
                        else:
                            transport_mode = "udp"
                            if "client_port=" in transport:
                                ports = transport.split("client_port=")[1].split(";")[0].split("-")
                                client_rtp_port = int(ports[0])
                            response = (
                                f"RTSP/1.0 200 OK\r\nCSeq: {cseq}\r\n"
                                f"Transport: RTP/AVP;unicast;client_port={client_rtp_port}-{client_rtp_port + 1};server_port=6004-6005\r\n"
                                f"Session: {session_id}\r\n\r\n"
                            )
                    case "OPTIONS":
                        response = f"RTSP/1.0 200 OK\r\nCSeq: {cseq}\r\nPublic: OPTIONS, DESCRIBE, SETUP, PLAY, TEARDOWN\r\n\r\n"
                    case "DESCRIBE":
                        sdp = (
                            f"v=0\r\n"
                            f"o=- 0 0 IN IP4 127.0.0.1\r\n"
                            f"s=Python RTSP Emulator\r\n"
                            f"c=IN IP4 127.0.0.1\r\n"
                            f"t=0 0\r\n"
                            f"m=video 0 RTP/AVP 26\r\n"
                            f"a=rtpmap:26 JPEG/90000\r\n"
                        )
                        response = f"RTSP/1.0 200 OK\r\nCSeq: {cseq}\r\nContent-Type: application/sdp\r\nContent-Length: {len(sdp)}\r\n\r\n{sdp}"
                    case "PLAY":
                        response = f"RTSP/1.0 200 OK\r\nCSeq: {cseq}\r\nSession: {session_id}\r\nRTP-Info: url={url};seq=1;rtptime=0\r\n\r\n"
                        send(response.encode('utf-8'))

                        if not streaming and (transport_mode == "tcp" or client_rtp_port):
                            streaming = True
                            stop_stream_event.clear()
                            if transport_mode == "tcp":
                                stream_thread = threading.Thread(
                                    target=self.stream_rtp_tcp,
                                    args=(send, rtp_channel, stop_stream_event, client_addr),
                                    daemon=True
                                )
                            else:
                                stream_thread = threading.Thread(
                                    target=self.stream_rtp,
                                    args=(client_addr[0], client_rtp_port, stop_stream_event),
                                    daemon=True
                                )
                            stream_thread.start()
                        continue
                    case "TEARDOWN":
                        response = f"RTSP/1.0 200 OK\r\nCSeq: {cseq}\r\nSession: {session_id}\r\n\r\n"
                        send(response.encode('utf-8'))
                        break
                    case _:
                        response = f"RTSP/1.0 404 Not Found\r\nCSeq: {cseq}\r\n\r\n"

                send(response.encode('utf-8'))

        except Exception as e:
            print(f"[RTSP] Client session error: {e}")
        finally:
            stop_stream_event.set()
            if stream_thread:
                stream_thread.join(timeout=1.0)
            client_sock.close()
            self.streamer.client_disconnected()
            print(f"[RTSP] Client disconnected: {client_addr}")

    def stream_rtp(self, client_ip, rtp_port, stop_event):
        udp_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        seq_num = 0
        timestamp = 0
        ssrc = 123456

        print(f"[RTP] Thread started on {client_ip}:{rtp_port}")

        while not stop_event.is_set() and self.streamer.running:
            start_time = time.time()
            fps = max(1, self.streamer.fps)
            sleep_time = 1.0 / fps

            jpeg = self.streamer.get_jpeg()
            if jpeg is not None:
                _, payload, (h, w) = jpeg

                byte0 = (2 << 6)
                byte1 = (1 << 7) | 26
                timestamp += int(90000 / fps)
                if timestamp >= 0xFFFFFFFF: timestamp = 0
                rtp_header = struct.pack('!BBHII', byte0, byte1, seq_num, timestamp, ssrc)

                width_b = min(255, w // 8)
                height_b = min(255, h // 8)
                jpeg_header = struct.pack('!BBBBBBBB', 0, 0, 0, 0, 1, 70, width_b, height_b)

                packet = rtp_header + jpeg_header + payload

                try:
                    if len(packet) <= 65507:
                        udp_sock.sendto(packet, (client_ip, rtp_port))
                        self.streamer.add_sent_bytes(len(packet))
                    else:
                        self.streamer.warn_oversize(len(packet), 65507)
                    seq_num = (seq_num + 1) % 65536
                except Exception:
                    break

            elapsed = time.time() - start_time
            if elapsed < sleep_time:
                time.sleep(sleep_time - elapsed)

        udp_sock.close()
        print(f"[RTP] Thread {client_ip}:{rtp_port} is stopped")

    def stream_rtp_tcp(self, send, channel, stop_event, client_addr):
        seq_num = 0
        timestamp = 0
        ssrc = 123456

        print(f"[RTP] TCP interleaved thread started for {client_addr} on channel {channel}")

        while not stop_event.is_set() and self.streamer.running:
            start_time = time.time()
            fps = max(1, self.streamer.fps)
            sleep_time = 1.0 / fps

            jpeg = self.streamer.get_jpeg()
            if jpeg is not None:
                _, payload, (h, w) = jpeg

                byte0 = (2 << 6)
                byte1 = (1 << 7) | 26
                timestamp += int(90000 / fps)
                if timestamp >= 0xFFFFFFFF: timestamp = 0
                rtp_header = struct.pack('!BBHII', byte0, byte1, seq_num, timestamp, ssrc)

                width_b = min(255, w // 8)
                height_b = min(255, h // 8)
                jpeg_header = struct.pack('!BBBBBBBB', 0, 0, 0, 0, 1, 70, width_b, height_b)

                rtp_packet = rtp_header + jpeg_header + payload

                if len(rtp_packet) <= 0xFFFF:
                    packet = b'$' + bytes([channel]) + struct.pack('!H', len(rtp_packet)) + rtp_packet
                    try:
                        send(packet)
                        self.streamer.add_sent_bytes(len(packet))
                    except Exception:
                        break
                else:
                    self.streamer.warn_oversize(len(rtp_packet), 0xFFFF)
                seq_num = (seq_num + 1) % 65536

            elapsed = time.time() - start_time
            if elapsed < sleep_time:
                time.sleep(sleep_time - elapsed)

        print(f"[RTP] TCP interleaved thread for {client_addr} is stopped")

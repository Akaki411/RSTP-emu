import struct

from core.gige_server import (
    GigEVisionServer,
    build_discovery_ack_payload,
    PIXEL_FORMAT_RGB8,
    REG_ACQUISITION_START,
    REG_ACQUISITION_STOP,
)

REG_WIDTH = 0x00011000
REG_HEIGHT = 0x00011004
REG_PIXEL_FORMAT = 0x00011008
REG_PAYLOAD_SIZE = 0x0001100C
REG_ACQUISITION_MODE = 0x00011010
REG_TLPARAMS_LOCKED = 0x00011014

URL_MEM_ADDR = 0x0200
URL_MEM_SIZE = 0x0200
XML_MEM_ADDR = 0x00020000


def _build_genapi_xml():
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<RegisterDescription\n'
        '    ModelName="GenICam Device" VendorName="RTSP-emu"\n'
        '    StandardNameSpace="GEV"\n'
        '    SchemaMajorVersion="1" SchemaMinorVersion="1" SchemaSubMinorVersion="0"\n'
        '    MajorVersion="1" MinorVersion="0" SubMinorVersion="0"\n'
        '    ToolTip="RTSP-emu GenICam node map"\n'
        '    ProductGuid="6d1a0000-0000-4000-8000-000000000001"\n'
        '    VersionGuid="6d1a0000-0000-4000-8000-000000000002"\n'
        '    xmlns="http://www.genicam.org/GenApi/Version_1_1"\n'
        '    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"\n'
        '    xsi:schemaLocation="http://www.genicam.org/GenApi/Version_1_1'
        ' http://www.genicam.org/GenApi/GenApiSchema_Version_1_1.xsd">\n'
        '  <Category Name="Root" NameSpace="Standard">\n'
        '    <pFeature>ImageFormatControl</pFeature>\n'
        '    <pFeature>AcquisitionControl</pFeature>\n'
        '  </Category>\n'
        '  <Category Name="ImageFormatControl" NameSpace="Standard">\n'
        '    <pFeature>Width</pFeature>\n'
        '    <pFeature>Height</pFeature>\n'
        '    <pFeature>PixelFormat</pFeature>\n'
        '    <pFeature>PayloadSize</pFeature>\n'
        '  </Category>\n'
        '  <Category Name="AcquisitionControl" NameSpace="Standard">\n'
        '    <pFeature>AcquisitionMode</pFeature>\n'
        '    <pFeature>AcquisitionStart</pFeature>\n'
        '    <pFeature>AcquisitionStop</pFeature>\n'
        '  </Category>\n'
        '  <Integer Name="Width" NameSpace="Standard">\n'
        '    <pValue>WidthReg</pValue><Min>1</Min><Max>65536</Max><Inc>1</Inc>\n'
        '  </Integer>\n'
        '  <IntReg Name="WidthReg">\n'
        f'    <Address>0x{REG_WIDTH:08X}</Address><Length>4</Length>\n'
        '    <AccessMode>RO</AccessMode><pPort>Device</pPort><Sign>Unsigned</Sign>\n'
        '    <Endianess>BigEndian</Endianess>\n'
        '  </IntReg>\n'
        '  <Integer Name="Height" NameSpace="Standard">\n'
        '    <pValue>HeightReg</pValue><Min>1</Min><Max>65536</Max><Inc>1</Inc>\n'
        '  </Integer>\n'
        '  <IntReg Name="HeightReg">\n'
        f'    <Address>0x{REG_HEIGHT:08X}</Address><Length>4</Length>\n'
        '    <AccessMode>RO</AccessMode><pPort>Device</pPort><Sign>Unsigned</Sign>\n'
        '    <Endianess>BigEndian</Endianess>\n'
        '  </IntReg>\n'
        '  <Enumeration Name="PixelFormat" NameSpace="Standard">\n'
        '    <EnumEntry Name="RGB8" NameSpace="Standard">\n'
        f'      <Value>0x{PIXEL_FORMAT_RGB8:08X}</Value>\n'
        '    </EnumEntry>\n'
        '    <pValue>PixelFormatReg</pValue>\n'
        '  </Enumeration>\n'
        '  <IntReg Name="PixelFormatReg">\n'
        f'    <Address>0x{REG_PIXEL_FORMAT:08X}</Address><Length>4</Length>\n'
        '    <AccessMode>RW</AccessMode><pPort>Device</pPort><Sign>Unsigned</Sign>\n'
        '    <Endianess>BigEndian</Endianess>\n'
        '  </IntReg>\n'
        '  <Integer Name="PayloadSize" NameSpace="Standard">\n'
        '    <pValue>PayloadSizeReg</pValue>\n'
        '  </Integer>\n'
        '  <IntReg Name="PayloadSizeReg">\n'
        f'    <Address>0x{REG_PAYLOAD_SIZE:08X}</Address><Length>4</Length>\n'
        '    <AccessMode>RO</AccessMode><pPort>Device</pPort><Sign>Unsigned</Sign>\n'
        '    <Endianess>BigEndian</Endianess>\n'
        '  </IntReg>\n'
        '  <Enumeration Name="AcquisitionMode" NameSpace="Standard">\n'
        '    <EnumEntry Name="Continuous" NameSpace="Standard"><Value>0</Value></EnumEntry>\n'
        '    <pValue>AcquisitionModeReg</pValue>\n'
        '  </Enumeration>\n'
        '  <IntReg Name="AcquisitionModeReg">\n'
        f'    <Address>0x{REG_ACQUISITION_MODE:08X}</Address><Length>4</Length>\n'
        '    <AccessMode>RW</AccessMode><pPort>Device</pPort><Sign>Unsigned</Sign>\n'
        '    <Endianess>BigEndian</Endianess>\n'
        '  </IntReg>\n'
        '  <Command Name="AcquisitionStart" NameSpace="Standard">\n'
        '    <pValue>AcquisitionStartReg</pValue><CommandValue>1</CommandValue>\n'
        '  </Command>\n'
        '  <IntReg Name="AcquisitionStartReg">\n'
        f'    <Address>0x{REG_ACQUISITION_START:08X}</Address><Length>4</Length>\n'
        '    <AccessMode>WO</AccessMode><pPort>Device</pPort><Sign>Unsigned</Sign>\n'
        '    <Endianess>BigEndian</Endianess>\n'
        '  </IntReg>\n'
        '  <Command Name="AcquisitionStop" NameSpace="Standard">\n'
        '    <pValue>AcquisitionStopReg</pValue><CommandValue>1</CommandValue>\n'
        '  </Command>\n'
        '  <IntReg Name="AcquisitionStopReg">\n'
        f'    <Address>0x{REG_ACQUISITION_STOP:08X}</Address><Length>4</Length>\n'
        '    <AccessMode>WO</AccessMode><pPort>Device</pPort><Sign>Unsigned</Sign>\n'
        '    <Endianess>BigEndian</Endianess>\n'
        '  </IntReg>\n'
        '  <Port Name="Device" NameSpace="Standard"/>\n'
        '</RegisterDescription>\n'
    )


def _pad(data, offset, count):
    chunk = data[offset:offset + count]
    if len(chunk) < count:
        chunk = chunk + bytes(count - len(chunk))
    return chunk


class GenICamServer(GigEVisionServer):
    CONFIG_PREFIX = "gige"
    LOG_TAG = "GIGE"

    def __init__(self, streamer):
        super().__init__(streamer)
        self.xml = _build_genapi_xml().encode("utf-8")
        self.url = f"Local:rtsp_emu.xml;{XML_MEM_ADDR:08X};{len(self.xml):08X}".encode("ascii")
        self.registers[REG_PIXEL_FORMAT] = PIXEL_FORMAT_RGB8
        self.registers[REG_ACQUISITION_MODE] = 0

    def _discovery_payload(self):
        return build_discovery_ack_payload(model="GenICam Device")

    def _dims(self):
        seq, frame = self.streamer.snapshot()
        if frame is not None:
            return frame.shape[1], frame.shape[0]
        return self.config.get("frame_width", 640), self.config.get("frame_height", 480)

    def _read_register(self, address):
        if address == REG_WIDTH:
            return self._dims()[0]
        if address == REG_HEIGHT:
            return self._dims()[1]
        if address == REG_PAYLOAD_SIZE:
            w, h = self._dims()
            return w * h * 3
        if address == REG_PIXEL_FORMAT:
            return self.registers.get(REG_PIXEL_FORMAT, PIXEL_FORMAT_RGB8)
        return super()._read_register(address)

    def _read_mem(self, address, count):
        if URL_MEM_ADDR <= address < URL_MEM_ADDR + URL_MEM_SIZE:
            return _pad(self.url, address - URL_MEM_ADDR, count)
        if XML_MEM_ADDR <= address < XML_MEM_ADDR + len(self.xml) + 4:
            return _pad(self.xml, address - XML_MEM_ADDR, count)
        if count == 4:
            return struct.pack("!I", self._read_register(address) & 0xFFFFFFFF)
        return bytes(count)

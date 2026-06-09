import serial
import serial.tools.list_ports
import struct
import time
from threading import Lock


class ModbusRTUClient:
    def __init__(self, port=None, baudrate=9600, bytesize=8, parity='N', stopbits=1, slave_id=0x11):
        self.port = port
        self.baudrate = baudrate
        self.bytesize = bytesize
        self.parity = parity
        self.stopbits = stopbits
        self.slave_id = slave_id
        self.serial = None
        self.lock = Lock()
        self.connected = False
    
    def get_available_ports(self):
        """获取可用串口列表"""
        ports = serial.tools.list_ports.comports()
        return [{'port': port.device, 'description': port.description} for port in ports]
    
    def connect(self, port):
        """连接串口"""
        try:
            self.serial = serial.Serial(
                port=port,
                baudrate=self.baudrate,
                bytesize=self.bytesize,
                parity=self.parity,
                stopbits=self.stopbits,
                timeout=1
            )
            self.connected = True
            self.port = port
            return True, "连接成功"
        except Exception as e:
            self.connected = False
            return False, f"连接失败: {str(e)}"
    
    def disconnect(self):
        """断开串口连接"""
        if self.serial and self.serial.is_open:
            self.serial.close()
        self.connected = False
        return True, "已断开连接"
    
    def calculate_crc(self, data):
        """计算Modbus CRC16校验"""
        crc = 0xFFFF
        for byte in data:
            crc ^= byte
            for _ in range(8):
                if crc & 0x0001:
                    crc = (crc >> 1) ^ 0xA001
                else:
                    crc >>= 1
        return crc
    
    def send_command(self, command):
        """发送命令并接收响应"""
        with self.lock:
            if not self.connected or not self.serial or not self.serial.is_open:
                return None, "设备未连接"
            
            try:
                # 发送命令
                self.serial.write(command)
                time.sleep(0.1)
                
                # 接收响应
                response = self.serial.read(256)
                return response, None
            except Exception as e:
                return None, f"通信错误: {str(e)}"
    
    def reset_valve(self):
        """复位切换阀"""
        # 11 05 00 00 FF 00 8E AA
        command = bytes([0x11, 0x05, 0x00, 0x00, 0xFF, 0x00, 0x8E, 0xAA])
        response, error = self.send_command(command)
        if error:
            return False, error
        return True, "复位成功"
    
    def switch_position(self, position):
        """切换至指定位置 (1-6)"""
        if position < 1 or position > 6:
            return False, "位置必须在1-6之间"
        
        # 构建命令
        position_reg = position  # 0001-0006
        command = bytes([0x11, 0x05, 0x00, position_reg, 0xFF, 0x00])
        
        # 计算CRC
        crc = self.calculate_crc(command)
        command += bytes([crc & 0xFF, (crc >> 8) & 0xFF])
        
        response, error = self.send_command(command)
        if error:
            return False, error
        return True, f"已切换至{position}号口"
    
    def set_speed(self, speed):
        """设置切换速度: 'low', 'medium', 'high'"""
        speed_map = {
            'low': 0x10,
            'medium': 0x20,
            'high': 0x30
        }
        
        if speed not in speed_map:
            return False, "速度档位错误，请使用 'low', 'medium', 'high'"
        
        speed_reg = speed_map[speed]
        command = bytes([0x11, 0x05, 0x00, speed_reg, 0xFF, 0x00])
        
        # 计算CRC
        crc = self.calculate_crc(command)
        command += bytes([crc & 0xFF, (crc >> 8) & 0xFF])
        
        response, error = self.send_command(command)
        if error:
            return False, error
        return True, f"速度已设置为{speed}"
    
    def query_status(self):
        """查询阀位置和速度状态"""
        # 11 04 00 00 00 02 73 5B
        command = bytes([0x11, 0x04, 0x00, 0x00, 0x00, 0x02, 0x73, 0x5B])
        
        response, error = self.send_command(command)
        if error:
            return None, None, error
        
        if len(response) < 9:
            return None, None, "响应数据长度不足"
        
        # 解析速度状态
        speed_byte = response[3]  # 第4个字节
        speed_map = {
            0x4C: 'low',
            0x4D: 'medium',
            0x48: 'high'
        }
        speed = speed_map.get(speed_byte, 'unknown')
        
        # 解析位置
        position_byte = response[6]  # 第7个字节
        if position_byte == 0x00:
            position = 'reset'
        elif 1 <= position_byte <= 6:
            position = str(position_byte)
        else:
            position = 'unknown'
        
        return position, speed, None
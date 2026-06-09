import threading
import time
from modbus_client import ModbusRTUClient


class ValveController:
    def __init__(self):
        self.client = ModbusRTUClient()
        self.current_position = 'reset'
        self.current_speed = 'medium'
        self.query_thread = None
        self.query_running = False
        self.query_interval = 2.25  # 查询间隔（秒）
        self.status_callback = None
    
    def get_available_ports(self):
        """获取可用串口"""
        return self.client.get_available_ports()
    
    def connect(self, port):
        """连接阀门"""
        success, message = self.client.connect(port)
        if success:
            # 启动状态查询线程
            self.start_status_query()
        return success, message
    
    def disconnect(self):
        """断开连接"""
        self.stop_status_query()
        success, message = self.client.disconnect()
        return success, message
    
    def reset(self):
        """复位阀门"""
        success, message = self.client.reset_valve()
        if success:
            self.current_position = 'reset'
        return success, message
    
    def switch_to_position(self, position):
        """切换至指定位置"""
        success, message = self.client.switch_position(position)
        if success:
            self.current_position = str(position)
        return success, message
    
    def set_speed(self, speed):
        """设置速度"""
        success, message = self.client.set_speed(speed)
        if success:
            self.current_speed = speed
        return success, message
    
    def query_status(self):
        """查询状态"""
        position, speed, error = self.client.query_status()
        if not error:
            if position is not None:
                self.current_position = position
            if speed is not None:
                self.current_speed = speed
            return True, position, speed
        return False, None, error
    
    def start_status_query(self):
        """启动定时查询"""
        if self.query_thread is None or not self.query_thread.is_alive():
            self.query_running = True
            self.query_thread = threading.Thread(target=self._status_query_loop, daemon=True)
            self.query_thread.start()
    
    def stop_status_query(self):
        """停止定时查询"""
        self.query_running = False
        if self.query_thread:
            self.query_thread.join(timeout=1)
    
    def _status_query_loop(self):
        """状态查询循环"""
        while self.query_running and self.client.connected:
            success, position, speed = self.query_status()
            if self.status_callback and success:
                self.status_callback(position, speed)
            time.sleep(self.query_interval)
    
    def get_current_status(self):
        """获取当前状态"""
        return {
            'position': self.current_position,
            'speed': self.current_speed,
            'connected': self.client.connected,
            'port': self.client.port if self.client.connected else None
        }
    
    def set_status_callback(self, callback):
        """设置状态更新回调"""
        self.status_callback = callback
from flask import Flask, render_template, request, jsonify
from flask_cors import CORS
from valve_control import ValveController
import logging

app = Flask(__name__)
CORS(app)  # 启用CORS支持

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 全局阀门控制器实例
valve = ValveController()

# 存储缓存的状态数据
cached_status = {
    'position': 'reset',
    'speed': 'medium',
    'connected': False,
    'port': None
}


def update_cached_status(position=None, speed=None):
    """更新缓存的状态"""
    if position is not None:
        cached_status['position'] = position
    if speed is not None:
        cached_status['speed'] = speed
    cached_status['connected'] = valve.client.connected
    cached_status['port'] = valve.client.port if valve.client.connected else None


# 设置状态回调
valve.set_status_callback(update_cached_status)


@app.route('/')
def index():
    """Web GUI主页"""
    return render_template('index.html')


@app.route('/api/ports', methods=['GET'])
def get_ports():
    """获取可用串口列表"""
    ports = valve.get_available_ports()
    return jsonify({'success': True, 'ports': ports})


@app.route('/api/connect', methods=['POST'])
def connect():
    """连接阀门"""
    data = request.get_json()
    port = data.get('port')
    
    if not port:
        return jsonify({'success': False, 'message': '请指定串口'})
    
    success, message = valve.connect(port)
    if success:
        # 连接成功后立即查询一次状态
        valve.query_status()
        update_cached_status()
    
    return jsonify({'success': success, 'message': message})


@app.route('/api/disconnect', methods=['POST'])
def disconnect():
    """断开连接"""
    success, message = valve.disconnect()
    update_cached_status()
    return jsonify({'success': success, 'message': message})


@app.route('/api/reset', methods=['POST'])
def reset():
    """复位阀门"""
    if not valve.client.connected:
        return jsonify({'success': False, 'message': '设备未连接'})
    
    success, message = valve.reset()
    update_cached_status()
    return jsonify({'success': success, 'message': message})


@app.route('/api/position/<int:position>', methods=['POST'])
def set_position(position):
    """切换阀门位置"""
    if not valve.client.connected:
        return jsonify({'success': False, 'message': '设备未连接'})
    
    if position < 1 or position > 6:
        return jsonify({'success': False, 'message': '位置必须在1-6之间'})
    
    success, message = valve.switch_to_position(position)
    update_cached_status()
    return jsonify({'success': success, 'message': message})


@app.route('/api/speed/<speed>', methods=['POST'])
def set_speed(speed):
    """设置切换速度"""
    if not valve.client.connected:
        return jsonify({'success': False, 'message': '设备未连接'})
    
    if speed not in ['low', 'medium', 'high']:
        return jsonify({'success': False, 'message': '速度档位错误，请使用 low/medium/high'})
    
    success, message = valve.set_speed(speed)
    update_cached_status()
    return jsonify({'success': success, 'message': message})


@app.route('/api/status', methods=['GET'])
def get_status():
    """获取当前状态（从缓存读取）"""
    return jsonify({
        'success': True,
        'status': cached_status
    })


@app.route('/api/query', methods=['POST'])
def query_status():
    """主动查询阀门状态"""
    if not valve.client.connected:
        return jsonify({'success': False, 'message': '设备未连接'})
    
    success, position, error = valve.query_status()
    if success:
        update_cached_status(position, valve.current_speed)
        return jsonify({
            'success': True,
            'position': position,
            'speed': valve.current_speed
        })
    else:
        return jsonify({'success': False, 'message': error})


# API文档路由
@app.route('/api/docs', methods=['GET'])
def api_docs():
    """API使用文档"""
    docs = {
        'endpoints': {
            'GET /api/ports': '获取可用串口列表',
            'POST /api/connect': '连接阀门（需要JSON: {"port": "COM1"}）',
            'POST /api/disconnect': '断开连接',
            'POST /api/reset': '复位阀门',
            'POST /api/position/<position>': '切换位置（1-6）',
            'POST /api/speed/<speed>': '设置速度（low/medium/high）',
            'GET /api/status': '获取当前状态（从缓存）',
            'POST /api/query': '主动查询阀门状态'
        },
        'examples': {
            'connect': 'curl -X POST http://localhost:5036/api/connect -H "Content-Type: application/json" -d \'{"port": "COM3"}\'',
            'set_position': 'curl -X POST http://localhost:5036/api/position/3',
            'set_speed': 'curl -X POST http://localhost:5036/api/speed/high',
            'get_status': 'curl http://localhost:5036/api/status'
        }
    }
    return jsonify(docs)


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5036, debug=True)
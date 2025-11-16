import json
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pymodbus.client import ModbusTcpClient
import struct

# Modbus配置参数
TCP_IP = "172.16.212.12"  # 替换为你的转换设备IP
TCP_PORT = 8899  # Modbus TCP端口
HTTP_PORT = 9999  # HTTP服务器端口


class ModbusHandler:
    """Modbus数据处理类"""

    @staticmethod
    def get_client():
        """创建并返回Modbus TCP客户端连接"""
        client = ModbusTcpClient(TCP_IP, port=TCP_PORT)
        if not client.connect():
            raise Exception("无法连接到Modbus TCP设备")
        return client

    @staticmethod
    def get_active_power():
        """获取当前功率"""
        client = None
        try:
            client = ModbusHandler.get_client()
            target_address = 0x2012
            read_response = client.read_holding_registers(
                address=target_address,
                count=2,
            )
            registers = read_response.registers
            if len(registers) != 2:
                raise f"预期2个寄存器，实际收到{len(registers)}个"

            value1 = registers[0]
            value2 = registers[1]
            combined_value = (value1 << 16) | value2
            combined_value = combined_value & 0x7FFFFFFF
            float_value = struct.unpack('>f', struct.pack('>I', combined_value))[0] * 0.1
            return round(float_value, 2)
        except Exception as e:
            raise Exception(f"获取功率数据错误: {str(e)}")
        finally:
            if client:
                client.close()

    @staticmethod
    def get_total_kwh():
        """获取总电能"""
        client = None
        try:
            client = ModbusHandler.get_client()
            target_address = 0x1028
            read_response = client.read_holding_registers(
                address=target_address,
                count=2,
            )
            registers = read_response.registers
            if len(registers) != 2:
                raise f"预期2个寄存器，实际收到{len(registers)}个"

            value1 = registers[0]
            value2 = registers[1]
            combined_value = (value1 << 16) | value2
            combined_value = combined_value & 0x7FFFFFFF
            float_value = struct.unpack('>f', struct.pack('>I', combined_value))[0]
            return round(float_value, 2)
        except Exception as e:
            raise Exception(f"获取电能数据错误: {str(e)}")
        finally:
            if client:
                client.close()


class HttpServerHandler(BaseHTTPRequestHandler):
    """HTTP请求处理器"""

    def _set_response(self, status_code=200, content_type="application/json"):
        """设置HTTP响应头"""
        self.send_response(status_code)
        self.send_header('Content-type', content_type)
        self.end_headers()

    def do_GET(self):
        """处理GET请求"""
        try:
            # 功率接口
            if self.path == '/api/power':
                power = ModbusHandler.get_active_power()
                response = {
                    "status": "success",
                    "value": power,
                    "unit": "W",
                    "timestamp": time.time()
                }
                self._set_response()
                self.wfile.write(json.dumps(response).encode('utf-8'))

            # 电能接口
            elif self.path == '/api/energy':
                energy = ModbusHandler.get_total_kwh()
                response = {
                    "status": "success",
                    "value": energy,
                    "unit": "kWh",
                    "timestamp": time.time()
                }
                self._set_response()
                self.wfile.write(json.dumps(response).encode('utf-8'))

            # 健康检查接口
            elif self.path == '/health':
                response = {"status": "running", "timestamp": time.time()}
                self._set_response()
                self.wfile.write(json.dumps(response).encode('utf-8'))

            # 未知路径
            else:
                self._set_response(404)
                response = {"status": "error", "message": "路径不存在"}
                self.wfile.write(json.dumps(response).encode('utf-8'))

        except Exception as e:
            self._set_response(500)
            response = {"status": "error", "message": str(e)}
            self.wfile.write(json.dumps(response).encode('utf-8'))


def run_server():
    """启动HTTP服务器"""
    server_address = ('', HTTP_PORT)
    httpd = HTTPServer(server_address, HttpServerHandler)
    print(f"启动HTTP服务器，监听端口 {HTTP_PORT}...")
    print(f"可用接口:")
    print(f"  http://localhost:{HTTP_PORT}/api/power - 获取当前功率")
    print(f"  http://localhost:{HTTP_PORT}/api/energy - 获取总电能")
    print(f"  http://localhost:{HTTP_PORT}/health - 健康检查")

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    httpd.server_close()
    print("服务器已关闭")


if __name__ == '__main__':
    run_server()

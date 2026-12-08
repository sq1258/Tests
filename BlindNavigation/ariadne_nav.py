"""
ariadne_nav.py - 导航模块
支持百度地图API和高德地图API
提供路线规划、实时位置更新、偏航重规划功能
"""

import time
import math
import logging
import requests
from typing import Optional, Dict, Any
from urllib.parse import quote

logger = logging.getLogger("ARIADNE.nav")


class NavigationModule:
    """导航核心模块"""

    def __init__(self, config):
        self.config = config
        self.destination = ""
        self.dest_lat = 0.0
        self.dest_lon = 0.0
        self.route_steps = []
        self.current_step_index = 0
        self._last_update = 0.0

        # 选择地图后端
        if config.map_provider == "baidu":
            self._backend = BaiduMapBackend(config.baidu_ak)
        else:
            self._backend = AMapBackend(config.amap_key)

        # GPS模块（树莓派用gpsd，手机用系统API注入）
        self._gps = GPSProvider()

    def set_destination(self, destination: str):
        """设置目的地并规划路线"""
        self.destination = destination
        logger.info(f"规划路线至：{destination}")
        try:
            coords = self._backend.geocode(destination)
            if coords:
                self.dest_lat, self.dest_lon = coords
                self.route_steps = []
                self.current_step_index = 0
                logger.info(f"目的地坐标：{self.dest_lat}, {self.dest_lon}")
        except Exception as e:
            logger.error(f"地理编码失败: {e}")

    def reroute(self, lat: float, lon: float):
        """偏航后重新规划"""
        logger.info("触发重新规划路线")
        self.route_steps = []
        self.current_step_index = 0

    def update(self, current_lat: float, current_lon: float) -> Optional[Dict]:
        """
        更新导航状态
        返回: {"instruction": str, "distance": float, "off_route": bool, "lat": float, "lon": float}
        """
        # 获取GPS位置
        gps_data = self._gps.get_location()
        if gps_data:
            current_lat = gps_data["lat"]
            current_lon = gps_data["lon"]
        elif current_lat == 0.0:
            return None

        # 还没有路线时，先规划
        if not self.route_steps and self.dest_lat != 0.0:
            self._plan_route(current_lat, current_lon)

        if not self.route_steps:
            return {"instruction": "", "distance": 0, "off_route": False,
                    "lat": current_lat, "lon": current_lon}

        # 获取当前步骤
        step = self.route_steps[self.current_step_index]
        dist_to_step = _haversine(current_lat, current_lon, step["lat"], step["lon"])

        # 检测偏航（偏离当前路段超过30米）
        off_route = dist_to_step > 30.0 and len(self.route_steps) > 1

        # 步骤推进
        if dist_to_step < 10.0:
            if self.current_step_index < len(self.route_steps) - 1:
                self.current_step_index += 1
                step = self.route_steps[self.current_step_index]
                dist_to_step = _haversine(current_lat, current_lon, step["lat"], step["lon"])
            else:
                return {"instruction": "您已到达目的地", "distance": 0,
                        "off_route": False, "lat": current_lat, "lon": current_lon}

        return {
            "instruction": step.get("instruction", ""),
            "distance": dist_to_step,
            "off_route": off_route,
            "lat": current_lat,
            "lon": current_lon
        }

    def _plan_route(self, origin_lat: float, origin_lon: float):
        """调用地图API规划步行路线"""
        try:
            steps = self._backend.walking_route(
                origin_lat, origin_lon,
                self.dest_lat, self.dest_lon
            )
            self.route_steps = steps
            self.current_step_index = 0
            logger.info(f"路线规划完成，共{len(steps)}个步骤")
        except Exception as e:
            logger.error(f"路线规划失败: {e}")


# ─────────────────────────────────────────────
# 百度地图后端
# ─────────────────────────────────────────────

class BaiduMapBackend:
    BASE = "https://api.map.baidu.com"

    def __init__(self, ak: str):
        self.ak = ak

    def geocode(self, address: str):
        """地理编码：地址→坐标"""
        url = f"{self.BASE}/geocoding/v3/?address={quote(address)}&output=json&ak={self.ak}"
        r = requests.get(url, timeout=10)
        data = r.json()
        if data.get("status") == 0:
            loc = data["result"]["location"]
            return loc["lat"], loc["lng"]
        return None

    def walking_route(self, o_lat, o_lon, d_lat, d_lon):
        """步行路线规划"""
        url = (f"{self.BASE}/direction/v2/walking?"
               f"origin={o_lat},{o_lon}&destination={d_lat},{d_lon}"
               f"&steps_info=1&ak={self.ak}")
        r = requests.get(url, timeout=15)
        data = r.json()
        steps = []
        if data.get("status") == 0:
            routes = data.get("result", {}).get("routes", [])
            if routes:
                for step in routes[0].get("steps", []):
                    steps.append({
                        "instruction": step.get("instructions", ""),
                        "lat": step.get("end_location", {}).get("lat", 0),
                        "lon": step.get("end_location", {}).get("lng", 0),
                        "distance": step.get("distance", 0)
                    })
        return steps


# ─────────────────────────────────────────────
# 高德地图后端
# ─────────────────────────────────────────────

class AMapBackend:
    BASE = "https://restapi.amap.com/v3"

    def __init__(self, key: str):
        self.key = key

    def geocode(self, address: str):
        url = f"{self.BASE}/geocode/geo?address={quote(address)}&key={self.key}"
        r = requests.get(url, timeout=10)
        data = r.json()
        if data.get("status") == "1" and data.get("geocodes"):
            loc = data["geocodes"][0]["location"].split(",")
            return float(loc[1]), float(loc[0])  # 高德返回经纬度顺序相反
        return None

    def walking_route(self, o_lat, o_lon, d_lat, d_lon):
        # 高德坐标格式：经度,纬度
        url = (f"{self.BASE}/direction/walking?"
               f"origin={o_lon},{o_lat}&destination={d_lon},{d_lat}&key={self.key}")
        r = requests.get(url, timeout=15)
        data = r.json()
        steps = []
        if data.get("status") == "1":
            paths = data.get("route", {}).get("paths", [])
            if paths:
                for step in paths[0].get("steps", []):
                    loc = step.get("polyline", "").split(";")[0].split(",") if step.get("polyline") else ["0", "0"]
                    steps.append({
                        "instruction": step.get("instruction", ""),
                        "lat": float(loc[1]) if len(loc) > 1 else 0,
                        "lon": float(loc[0]) if loc else 0,
                        "distance": float(step.get("distance", 0))
                    })
        return steps


# ─────────────────────────────────────────────
# GPS 提供者（树莓派 gpsd / 模拟）
# ─────────────────────────────────────────────

class GPSProvider:
    """GPS位置提供者，自动检测gpsd或注入外部位置"""

    def __init__(self):
        self._injected = None
        self._gpsd_available = False
        try:
            import gpsd
            gpsd.connect()
            self._gpsd_available = True
            logger.info("gpsd 连接成功")
        except Exception:
            logger.warning("gpsd 不可用，使用注入位置或模拟模式")

    def inject(self, lat: float, lon: float):
        """由外部（手机/小程序）注入GPS位置"""
        self._injected = {"lat": lat, "lon": lon}

    def get_location(self) -> Optional[Dict]:
        if self._injected:
            return self._injected
        if self._gpsd_available:
            try:
                import gpsd
                p = gpsd.get_current()
                return {"lat": p.lat, "lon": p.lon}
            except Exception:
                pass
        return None


# ─────────────────────────────────────────────
# 工具函数
# ─────────────────────────────────────────────

def _haversine(lat1, lon1, lat2, lon2) -> float:
    """计算两点间距离（米）"""
    R = 6371000
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlambda/2)**2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))

"""
ariadne_vision.py - 视觉感知模块
功能：
  1. 盲道（触觉铺装）检测 - 基于颜色分割 + YOLOv8n
  2. 障碍物检测和距离估算 - YOLOv8n / MobileNetV3
  3. 场景理解 - 调用多模态LLM（可选，5s间隔）
优化策略：
  - 分辨率降至320×240处理，减少推理延迟
  - YOLOv8n ONNX Runtime量化版，树莓派上约200ms/帧
  - 场景描述使用独立低频线程，不阻塞主循环
"""

import cv2
import numpy as np
import time
import logging
import threading
from typing import Optional, Dict

logger = logging.getLogger("ARIADNE.vision")

# 可检测的障碍物类别（COCO类别索引）
OBSTACLE_CLASSES = {
    0: "行人", 1: "自行车", 2: "汽车", 3: "摩托车",
    5: "公共汽车", 7: "卡车", 56: "椅子", 57: "沙发",
    58: "盆栽", 60: "餐桌", 62: "电视", 63: "笔记本",
    67: "手机", 73: "书", 77: "剪刀"
}

# 盲道颜色范围（黄色/米黄色，HSV空间）
TACTILE_PATH_HSV_LOWER = np.array([15, 80, 80])
TACTILE_PATH_HSV_UPPER = np.array([35, 255, 255])

# 处理分辨率
PROCESS_WIDTH = 320
PROCESS_HEIGHT = 240


class VisionModule:
    def __init__(self, config):
        self.config = config
        self._cap = None
        self._model = None
        self._last_scene_time = 0.0
        self._scene_cache = ""
        self._scene_lock = threading.Lock()
        self._init_camera()
        self._init_model()

    def _init_camera(self):
        try:
            self._cap = cv2.VideoCapture(self.config.camera_index)
            self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            self._cap.set(cv2.CAP_PROP_FPS, 15)
            logger.info(f"摄像头初始化完成 (index={self.config.camera_index})")
        except Exception as e:
            logger.warning(f"摄像头初始化失败: {e}")

    def _init_model(self):
        """加载目标检测模型"""
        model_name = self.config.vision_model
        try:
            if "yolo" in model_name.lower():
                from ultralytics import YOLO
                # 优先使用量化ONNX模型（体积小，速度快）
                import os
                onnx_path = f"models/{model_name}.onnx"
                if os.path.exists(onnx_path):
                    self._model = YOLO(onnx_path, task="detect")
                else:
                    self._model = YOLO(f"{model_name}.pt")
                    # 导出为ONNX供后续使用
                    self._model.export(format="onnx", imgsz=320, optimize=True)
                logger.info(f"YOLO模型加载成功: {model_name}")
            elif "mobilenet" in model_name.lower():
                self._model = _load_mobilenet_model()
                logger.info("MobileNet模型加载成功")
        except ImportError:
            logger.warning("ultralytics未安装，仅使用传统CV方法")
        except Exception as e:
            logger.error(f"模型加载失败: {e}")

    def process_frame(self) -> Optional[Dict]:
        """
        处理一帧图像
        返回: {
            "on_path": bool,       # 是否在盲道上
            "obstacle": bool,      # 是否有障碍
            "distance": float,     # 最近障碍距离(m)
            "desc": str,           # 障碍描述
            "scene": str           # 场景描述（低频更新）
        }
        """
        if self._cap is None or not self._cap.isOpened():
            return None

        ret, frame = self._cap.read()
        if not ret:
            return None

        # 缩放处理帧，提升速度
        small = cv2.resize(frame, (PROCESS_WIDTH, PROCESS_HEIGHT))

        result = {}

        # 1. 盲道检测
        result["on_path"] = self._detect_tactile_path(small)

        # 2. 障碍物检测
        obstacle_info = self._detect_obstacles(small, frame)
        result["obstacle"] = obstacle_info["detected"]
        result["distance"] = obstacle_info["distance"]
        result["desc"] = obstacle_info["description"]

        # 3. 场景描述（每5秒更新一次，不阻塞）
        now = time.time()
        if now - self._last_scene_time > 5.0:
            self._last_scene_time = now
            # 异步请求LLM场景描述
            threading.Thread(
                target=self._async_scene_describe,
                args=(frame.copy(),),
                daemon=True
            ).start()

        with self._scene_lock:
            result["scene"] = self._scene_cache

        return result

    def _detect_tactile_path(self, frame: np.ndarray) -> bool:
        """
        检测盲道（黄色触觉铺装）
        原理：HSV颜色空间检测黄色区域，判断画面底部中央是否有足够的盲道面积
        """
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, TACTILE_PATH_HSV_LOWER, TACTILE_PATH_HSV_UPPER)

        # 形态学操作去噪
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)

        # 只检测画面下半部分（脚下区域）
        h, w = mask.shape
        roi = mask[h//2:, w//4:3*w//4]
        path_ratio = np.sum(roi > 0) / roi.size

        return path_ratio > 0.15  # 盲道占画面15%以上认为在盲道上

    def _detect_obstacles(self, small_frame: np.ndarray, orig_frame: np.ndarray) -> Dict:
        """障碍物检测"""
        result = {"detected": False, "distance": 99.0, "description": ""}

        if self._model is None:
            # 无模型时用传统方法：光流+边缘检测
            return self._traditional_obstacle_detect(small_frame)

        try:
            detections = self._model(small_frame, verbose=False, conf=0.4)
            closest_dist = 99.0
            closest_desc = ""

            for det in detections[0].boxes:
                cls_id = int(det.cls[0])
                if cls_id not in OBSTACLE_CLASSES:
                    continue

                # 用边界框底部y坐标估算距离（简单透视估算）
                x1, y1, x2, y2 = det.xyxy[0].tolist()
                box_bottom_y = y2 / PROCESS_HEIGHT  # 归一化
                # 简单模型：底部y越大（越靠近画面底部）→距离越近
                estimated_dist = max(0.5, (1.0 - box_bottom_y) * 8.0)
                box_width = (x2 - x1) / PROCESS_WIDTH
                # 宽度修正
                estimated_dist = estimated_dist * (0.15 / max(box_width, 0.05))
                estimated_dist = min(estimated_dist, 10.0)

                if estimated_dist < closest_dist:
                    closest_dist = estimated_dist
                    closest_desc = OBSTACLE_CLASSES.get(cls_id, "障碍物")

            if closest_dist < 5.0:
                result = {
                    "detected": True,
                    "distance": round(closest_dist, 1),
                    "description": closest_desc
                }
        except Exception as e:
            logger.debug(f"YOLO推理异常: {e}")

        return result

    def _traditional_obstacle_detect(self, frame: np.ndarray) -> Dict:
        """无YOLO时的传统障碍检测（轮廓分析）"""
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        blur = cv2.GaussianBlur(gray, (5, 5), 0)
        edges = cv2.Canny(blur, 50, 150)

        # 关注画面中央下半部分
        h, w = edges.shape
        roi = edges[h//3:, w//4:3*w//4]
        edge_density = np.sum(roi > 0) / roi.size

        if edge_density > 0.12:
            return {"detected": True, "distance": 2.0, "description": "未知障碍物"}
        return {"detected": False, "distance": 99.0, "description": ""}

    def _async_scene_describe(self, frame: np.ndarray):
        """异步调用多模态LLM描述场景（用于更丰富的语音播报）"""
        try:
            import base64, requests
            _, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 60])
            img_b64 = base64.b64encode(buf).decode()

            # 调用本地Ollama多模态模型（如llava:7b或qwen-vl）
            payload = {
                "model": "llava:7b",
                "prompt": "用一句话简洁描述这张图片中行人面前的环境，特别提示可能的障碍或危险，中文回答，不超过20字",
                "images": [img_b64],
                "stream": False
            }
            resp = requests.post(
                "http://localhost:11434/api/generate",
                json=payload, timeout=8
            )
            if resp.status_code == 200:
                scene = resp.json().get("response", "").strip()
                with self._scene_lock:
                    self._scene_cache = scene
        except Exception as e:
            logger.debug(f"场景描述失败（非阻塞）: {e}")


def _load_mobilenet_model():
    """加载MobileNet SSD（备用轻量模型）"""
    import cv2
    net = cv2.dnn.readNetFromCaffe(
        "models/MobileNetSSD_deploy.prototxt",
        "models/MobileNetSSD_deploy.caffemodel"
    )
    return net

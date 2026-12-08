"""
ARIADNE - 盲人智能导航系统
Adaptive Road Intelligence and Acoustic Direction Navigation Engine

支持平台：树莓派 / Android (通过Kivy或BeeWare打包) / 手机PWA后端
作者：ARIADNE项目
依赖：见 requirements.txt
"""

import asyncio
import threading
import queue
import json
import time
import logging
from dataclasses import dataclass, field
from typing import Optional
from pathlib import Path

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s"
)
logger = logging.getLogger("ARIADNE")


# ─────────────────────────────────────────────
# 数据结构定义
# ─────────────────────────────────────────────

@dataclass
class NavigationState:
    """导航状态：汇总所有模块数据供AI决策"""
    # 位置
    latitude: float = 0.0
    longitude: float = 0.0
    heading: float = 0.0          # 朝向角度(°)
    speed: float = 0.0            # m/s

    # 当前导航步骤
    next_instruction: str = ""    # 如 "向前走50米后左转"
    distance_to_turn: float = 0.0 # 到下一个转弯的距离(m)
    off_route: bool = False

    # 视觉感知
    on_tactile_path: bool = True  # 是否在盲道上
    obstacle_detected: bool = False
    obstacle_description: str = ""
    obstacle_distance: float = 99.0  # 障碍物距离(m)
    scene_description: str = ""   # AI场景描述

    # 语音风格
    voice_style: str = "standard"  # standard / warm / urgent / slow
    voice_speed: float = 1.0        # 语速倍率

    # 时间戳
    timestamp: float = field(default_factory=time.time)


@dataclass
class SystemConfig:
    """系统配置，从config.json读取"""
    # 导航API
    map_provider: str = "baidu"        # "baidu" | "amap"
    baidu_ak: str = ""
    amap_key: str = ""

    # AI模型
    llm_backend: str = "ollama"        # "ollama" | "openai_compat"
    llm_model: str = "qwen2.5:3b"
    llm_base_url: str = "http://localhost:11434"
    vision_model: str = "yolov8n"      # "yolov8n" | "mobilenet"

    # 语音
    tts_engine: str = "espeak"         # "espeak" | "coqui" | "edge_tts"
    asr_engine: str = "vosk"           # "vosk" | "whisper_tiny"
    vosk_model_path: str = "models/vosk-model-cn-0.22"

    # 硬件
    camera_index: int = 0
    vibration_enabled: bool = True     # 盲杖振动马达
    audio_output: str = "default"

    # 行为
    announce_interval: float = 3.0    # 最短播报间隔(秒)
    obstacle_warn_distance: float = 2.0  # 障碍预警距离(m)
    tactile_path_check: bool = True    # 盲道偏离检测


def load_config(path: str = "config.json") -> SystemConfig:
    cfg = SystemConfig()
    p = Path(path)
    if p.exists():
        with open(p) as f:
            data = json.load(f)
        for k, v in data.items():
            if hasattr(cfg, k):
                setattr(cfg, k, v)
    return cfg


# ─────────────────────────────────────────────
# 核心控制器
# ─────────────────────────────────────────────

class ARIADNEController:
    """主控制器：协调所有子模块，驱动主循环"""

    def __init__(self, config: SystemConfig):
        self.config = config
        self.state = NavigationState()
        self._running = False
        self._audio_queue: queue.Queue = queue.Queue(maxsize=5)
        self._last_announce_time: float = 0.0

        # 延迟导入模块（树莓派可选禁用不需要的）
        self._init_modules()

    def _init_modules(self):
        from ariadne_nav import NavigationModule
        from ariadne_vision import VisionModule
        from ariadne_voice import VoiceModule, ASRModule

        self.nav = NavigationModule(self.config)
        self.vision = VisionModule(self.config)
        self.voice_out = VoiceModule(self.config)
        self.voice_in = ASRModule(self.config)

        logger.info("所有模块初始化完成")

    def start(self, destination: str = ""):
        """启动导航，destination为目的地名称或坐标"""
        self._running = True
        logger.info(f"ARIADNE 启动，目的地：{destination or '未设置'}")

        # 启动各模块线程
        threads = [
            threading.Thread(target=self._nav_loop, args=(destination,), daemon=True),
            threading.Thread(target=self._vision_loop, daemon=True),
            threading.Thread(target=self._asr_loop, daemon=True),
            threading.Thread(target=self._audio_output_loop, daemon=True),
        ]
        for t in threads:
            t.start()

        # 主决策循环（在主线程运行）
        try:
            asyncio.run(self._decision_loop())
        except KeyboardInterrupt:
            self.stop()

    def stop(self):
        self._running = False
        logger.info("ARIADNE 已停止")

    # ── 子循环 ──────────────────────────────────

    def _nav_loop(self, destination: str):
        """导航API轮询：更新位置、路线指令"""
        if destination:
            self.nav.set_destination(destination)
        while self._running:
            nav_info = self.nav.update(self.state.latitude, self.state.longitude)
            if nav_info:
                self.state.next_instruction = nav_info.get("instruction", "")
                self.state.distance_to_turn = nav_info.get("distance", 0)
                self.state.off_route = nav_info.get("off_route", False)
                lat, lon = nav_info.get("lat", 0), nav_info.get("lon", 0)
                if lat:
                    self.state.latitude = lat
                    self.state.longitude = lon
            time.sleep(1.0)

    def _vision_loop(self):
        """摄像头视觉处理：盲道检测 + 障碍物检测"""
        while self._running:
            result = self.vision.process_frame()
            if result:
                self.state.on_tactile_path = result.get("on_path", True)
                self.state.obstacle_detected = result.get("obstacle", False)
                self.state.obstacle_distance = result.get("distance", 99.0)
                self.state.obstacle_description = result.get("desc", "")
                # 每5秒更新一次完整场景描述（LLM调用较慢）
                if result.get("scene"):
                    self.state.scene_description = result["scene"]
            time.sleep(0.1)  # ~10fps

    def _asr_loop(self):
        """语音输入：识别用户指令并调整系统行为"""
        while self._running:
            text = self.voice_in.listen()
            if text:
                logger.info(f"用户指令：{text}")
                self._handle_voice_command(text)

    def _audio_output_loop(self):
        """串行化音频输出，防止多条语音同时播放"""
        while self._running:
            try:
                msg = self._audio_queue.get(timeout=0.5)
                self.voice_out.speak(msg["text"], style=msg.get("style", "standard"))
            except queue.Empty:
                continue

    def _enqueue_speech(self, text: str, style: str = "standard", priority: bool = False):
        """加入语音播报队列"""
        now = time.time()
        if not priority and (now - self._last_announce_time < self.config.announce_interval):
            return
        try:
            if priority:
                # 清空队列，优先播报紧急信息
                while not self._audio_queue.empty():
                    self._audio_queue.get_nowait()
            self._audio_queue.put_nowait({"text": text, "style": style})
            self._last_announce_time = now
        except queue.Full:
            pass

    # ── 主决策循环 ──────────────────────────────

    async def _decision_loop(self):
        """核心决策：根据综合状态生成语音指引"""
        from ariadne_llm import LLMDecisionEngine
        llm = LLMDecisionEngine(self.config)

        while self._running:
            await asyncio.sleep(0.5)

            s = self.state

            # 1. 紧急情况：障碍物预警（不走LLM，直接播报，低延迟）
            if s.obstacle_detected and s.obstacle_distance < self.config.obstacle_warn_distance:
                msg = f"警告！前方{s.obstacle_distance:.0f}米有障碍物，{s.obstacle_description}，请停步"
                self._enqueue_speech(msg, style="urgent", priority=True)
                continue

            # 2. 盲道偏离提示
            if not s.on_tactile_path and self.config.tactile_path_check:
                self._enqueue_speech("您已偏离盲道，请向左调整方向", style="urgent", priority=True)
                continue

            # 3. 路线偏航
            if s.off_route:
                self._enqueue_speech("已偏离规划路线，正在重新规划", style="standard")
                self.nav.reroute(s.latitude, s.longitude)
                continue

            # 4. 常规导航指令（走LLM润色）
            if s.next_instruction:
                raw = f"距下一个路口{s.distance_to_turn:.0f}米，{s.next_instruction}"
                # 调用LLM将简单指令转化为更自然、符合用户语音风格的语句
                spoken = await llm.enhance_instruction(
                    raw_instruction=raw,
                    scene=s.scene_description,
                    style=s.voice_style
                )
                self._enqueue_speech(spoken, style=s.voice_style)

    def _handle_voice_command(self, text: str):
        """处理语音指令"""
        from ariadne_voice import extract_voice_style
        text_lower = text.lower()

        # 目的地设置
        if any(k in text for k in ["去", "导航到", "带我去", "前往"]):
            dest = text.replace("导航到", "").replace("带我去", "").replace("去", "").replace("前往", "").strip()
            if dest:
                self.nav.set_destination(dest)
                self._enqueue_speech(f"好的，正在规划前往{dest}的路线", priority=True)

        # 停止
        elif any(k in text for k in ["停止", "取消导航", "结束"]):
            self._enqueue_speech("导航已停止")
            self.stop()

        # 重复上一条指令
        elif any(k in text for k in ["再说一次", "重复", "什么", "没听清"]):
            if self.state.next_instruction:
                self._enqueue_speech(self.state.next_instruction, priority=True)

        # 语音风格自适应（根据用户说话方式推断偏好）
        style = extract_voice_style(text)
        if style:
            self.state.voice_style = style
            logger.info(f"语音风格已调整为: {style}")

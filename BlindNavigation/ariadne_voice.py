"""
ariadne_voice.py - 语音输入/输出模块
功能：
  1. ASR（语音识别）：Vosk（离线） / Whisper-tiny（可选）
  2. TTS（语音合成）：espeak-ng（超轻量） / edge-tts（在线，音质好）
  3. 语音风格自适应：根据用户说话方式提取偏好风格
优化：
  - Vosk模型仅需~50MB，完全离线，树莓派可实时运行
  - espeak-ng无需下载，系统自带，延迟<100ms
  - edge-tts需要网络，但音质显著优于espeak
"""

import subprocess
import threading
import logging
import time
import re
from typing import Optional
from queue import Queue

logger = logging.getLogger("ARIADNE.voice")


# ─────────────────────────────────────────────
# TTS 语音合成
# ─────────────────────────────────────────────

class VoiceModule:
    """TTS语音输出"""

    STYLE_PARAMS = {
        "standard": {"rate": 160, "pitch": 50, "voice": "zh"},
        "warm":     {"rate": 140, "pitch": 45, "voice": "zh"},
        "urgent":   {"rate": 200, "pitch": 60, "voice": "zh"},
        "slow":     {"rate": 120, "pitch": 50, "voice": "zh"},
        "gentle":   {"rate": 130, "pitch": 48, "voice": "zh"},
    }

    def __init__(self, config):
        self.config = config
        self.engine = config.tts_engine
        self._lock = threading.Lock()
        self._check_engine()

    def _check_engine(self):
        if self.engine == "espeak":
            try:
                subprocess.run(["espeak-ng", "--version"], capture_output=True, timeout=3)
                logger.info("espeak-ng 可用")
            except FileNotFoundError:
                logger.warning("espeak-ng未找到，尝试降级到系统TTS")
                self.engine = "system"
        elif self.engine == "edge_tts":
            try:
                import edge_tts  # noqa
                logger.info("edge-tts 可用（需要网络）")
            except ImportError:
                logger.warning("edge-tts未安装，降级到espeak")
                self.engine = "espeak"

    def speak(self, text: str, style: str = "standard"):
        """播报文字，阻塞直到播放完成"""
        if not text:
            return
        params = self.STYLE_PARAMS.get(style, self.STYLE_PARAMS["standard"])

        with self._lock:
            try:
                if self.engine == "espeak":
                    self._speak_espeak(text, params)
                elif self.engine == "edge_tts":
                    self._speak_edge_tts(text, style)
                elif self.engine == "coqui":
                    self._speak_coqui(text)
                else:
                    self._speak_system(text)
            except Exception as e:
                logger.error(f"TTS播报失败: {e}")
                # 降级：直接打印（调试用）
                print(f"[VOICE] {text}")

    def _speak_espeak(self, text: str, params: dict):
        """espeak-ng: 超快，离线，音质一般"""
        cmd = [
            "espeak-ng", "-v", params["voice"],
            "-s", str(params["rate"]),
            "-p", str(params["pitch"]),
            text
        ]
        subprocess.run(cmd, timeout=30)

    def _speak_edge_tts(self, text: str, style: str):
        """edge-tts: 微软在线TTS，音质极好，需要网络"""
        import asyncio
        import edge_tts

        # 根据风格选择声音
        voice_map = {
            "standard": "zh-CN-XiaoxiaoNeural",
            "warm":     "zh-CN-XiaoyiNeural",
            "urgent":   "zh-CN-YunxiNeural",
            "slow":     "zh-CN-XiaoxiaoNeural",
        }
        voice = voice_map.get(style, "zh-CN-XiaoxiaoNeural")

        async def _tts():
            communicate = edge_tts.Communicate(text, voice)
            await communicate.save("/tmp/ariadne_tts.mp3")

        asyncio.run(_tts())
        subprocess.run(["mpg123", "-q", "/tmp/ariadne_tts.mp3"], timeout=60)

    def _speak_coqui(self, text: str):
        """Coqui TTS: 高质量本地TTS，需要GPU或慢速CPU"""
        from TTS.api import TTS
        tts = TTS("tts_models/zh-CN/baker/tacotron2-DDC-GST")
        tts.tts_to_file(text=text, file_path="/tmp/ariadne_tts.wav")
        subprocess.run(["aplay", "/tmp/ariadne_tts.wav"], timeout=60)

    def _speak_system(self, text: str):
        """系统TTS（macOS say / Windows SAPI / Linux festival）"""
        import platform
        system = platform.system()
        if system == "Darwin":
            subprocess.run(["say", "-v", "Ting-Ting", text], timeout=30)
        elif system == "Windows":
            subprocess.run(
                ["powershell", "-Command",
                 f"Add-Type -AssemblyName System.Speech; "
                 f"(New-Object System.Speech.Synthesis.SpeechSynthesizer).Speak('{text}')"],
                timeout=30
            )
        else:
            subprocess.run(["festival", "--tts"], input=text.encode(), timeout=30)


# ─────────────────────────────────────────────
# ASR 语音识别
# ─────────────────────────────────────────────

class ASRModule:
    """语音输入识别"""

    def __init__(self, config):
        self.config = config
        self.engine = config.asr_engine
        self._model = None
        self._recognizer = None
        self._init()

    def _init(self):
        if self.engine == "vosk":
            self._init_vosk()
        elif self.engine == "whisper_tiny":
            self._init_whisper()

    def _init_vosk(self):
        """Vosk: 完全离线，中文模型约50MB，树莓派可用"""
        try:
            from vosk import Model, KaldiRecognizer
            import sounddevice as sd
            model = Model(self.config.vosk_model_path)
            self._recognizer = KaldiRecognizer(model, 16000)
            self._model = model
            logger.info("Vosk ASR 初始化成功")
        except ImportError:
            logger.warning("vosk 未安装: pip install vosk sounddevice")
        except Exception as e:
            logger.error(f"Vosk 初始化失败: {e}")

    def _init_whisper(self):
        """Whisper tiny: 离线，精度高，速度较慢"""
        try:
            import whisper
            self._model = whisper.load_model("tiny")
            logger.info("Whisper tiny 初始化成功")
        except ImportError:
            logger.warning("openai-whisper 未安装")

    def listen(self, timeout: float = 5.0) -> Optional[str]:
        """
        监听麦克风输入，返回识别文字
        非阻塞：使用超时
        """
        if self.engine == "vosk" and self._recognizer:
            return self._listen_vosk(timeout)
        elif self.engine == "whisper_tiny" and self._model:
            return self._listen_whisper(timeout)
        return None

    def _listen_vosk(self, timeout: float) -> Optional[str]:
        """Vosk流式识别"""
        try:
            import sounddevice as sd
            import json

            with sd.RawInputStream(
                samplerate=16000, blocksize=4000,
                dtype="int16", channels=1
            ) as stream:
                start = time.time()
                while time.time() - start < timeout:
                    data, _ = stream.read(4000)
                    if self._recognizer.AcceptWaveform(bytes(data)):
                        result = json.loads(self._recognizer.Result())
                        text = result.get("text", "").strip()
                        if text:
                            return text
        except Exception as e:
            logger.debug(f"Vosk监听异常: {e}")
        return None

    def _listen_whisper(self, timeout: float) -> Optional[str]:
        """Whisper录音后识别"""
        try:
            import sounddevice as sd
            import numpy as np
            import io, wave

            audio = sd.rec(
                int(timeout * 16000),
                samplerate=16000, channels=1,
                dtype="float32"
            )
            sd.wait()
            result = self._model.transcribe(audio.flatten(), language="zh")
            return result.get("text", "").strip() or None
        except Exception as e:
            logger.debug(f"Whisper识别异常: {e}")
        return None


# ─────────────────────────────────────────────
# 语音风格提取
# ─────────────────────────────────────────────

def extract_voice_style(text: str) -> Optional[str]:
    """
    根据用户语音特征推断其偏好风格
    规则：
      - 语速快、字少 → urgent
      - 包含"慢"/"慢点"/"说慢" → slow
      - 包含"温柔"/"好听"/"好声音" → warm
      - 包含"轻声"/"小声"/"轻一点" → gentle
    这里是简单规则版，可替换为LLM风格分析
    """
    if not text:
        return None

    lower = text.lower()

    # 关键词匹配
    if any(k in lower for k in ["慢", "说慢", "慢点", "再慢"]):
        return "slow"
    if any(k in lower for k in ["温柔", "好听", "好声音", "声音好", "柔和"]):
        return "warm"
    if any(k in lower for k in ["小声", "轻声", "轻一点", "小一点"]):
        return "gentle"
    if any(k in lower for k in ["快点", "快一点", "说快", "急"]):
        return "urgent"

    # 语速推断（字/秒，需要配合录音时长，这里仅基于字数）
    word_count = len(re.findall(r"[\u4e00-\u9fff]", text))
    if word_count < 5:
        return "standard"  # 字太少无法推断

    return None  # 无明显倾向，不改变风格

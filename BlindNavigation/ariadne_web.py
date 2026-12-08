"""
ariadne_web.py - Web API服务端
提供HTTP接口供PWA/微信小程序/手机端接入

功能：
  - POST /navigate  : 开始导航
  - POST /gps       : 手机端推送GPS位置
  - GET  /status    : 获取当前导航状态
  - GET  /audio     : 流式获取TTS音频（SSE）
  - WebSocket /ws   : 双向实时通信（推荐）

手机端（PWA/小程序）只需：
  1. 获取GPS → POST /gps
  2. 传摄像头帧 → WebSocket /ws 发送 base64 图像
  3. 接收WebSocket消息获取语音指令，本地TTS播放

部署：
  uvicorn ariadne_web:app --host 0.0.0.0 --port 8765
  树莓派: 局域网内手机访问 http://192.168.x.x:8765
"""

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from typing import Optional
import asyncio
import json
import base64
import logging
import numpy as np
import cv2

from ariadne_main import ARIADNEController, load_config

logger = logging.getLogger("ARIADNE.web")
app = FastAPI(title="ARIADNE Navigation API")

# 全局控制器实例
config = load_config("config.json")
controller = ARIADNEController(config)
controller_started = False


# ─── 请求模型 ────────────────────────────────

class NavigateRequest(BaseModel):
    destination: str
    user_lat: Optional[float] = None
    user_lon: Optional[float] = None


class GPSUpdate(BaseModel):
    lat: float
    lon: float
    heading: Optional[float] = 0.0
    speed: Optional[float] = 0.0


# ─── REST 接口 ───────────────────────────────

@app.post("/navigate")
async def start_navigation(req: NavigateRequest):
    """开始导航到目的地"""
    global controller_started
    if req.user_lat:
        controller.nav._gps.inject(req.user_lat, req.user_lon)
    if not controller_started:
        asyncio.create_task(_run_controller(req.destination))
        controller_started = True
    else:
        controller.nav.set_destination(req.destination)
    return {"status": "ok", "message": f"正在规划前往 {req.destination} 的路线"}


@app.post("/gps")
async def update_gps(gps: GPSUpdate):
    """接收手机端推送的GPS位置"""
    controller.nav._gps.inject(gps.lat, gps.lon)
    controller.state.latitude = gps.lat
    controller.state.longitude = gps.lon
    controller.state.heading = gps.heading
    controller.state.speed = gps.speed
    return {"status": "ok"}


@app.get("/status")
async def get_status():
    """获取当前导航状态"""
    s = controller.state
    return {
        "on_tactile_path": s.on_tactile_path,
        "obstacle_detected": s.obstacle_detected,
        "obstacle_distance": s.obstacle_distance,
        "next_instruction": s.next_instruction,
        "distance_to_turn": s.distance_to_turn,
        "voice_style": s.voice_style,
        "off_route": s.off_route
    }


@app.post("/stop")
async def stop_navigation():
    controller.stop()
    global controller_started
    controller_started = False
    return {"status": "ok"}


# ─── WebSocket 双向通信 ──────────────────────

@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    """
    WebSocket双向通信：
    客户端发送 → {"type": "gps", "lat": ..., "lon": ...}
               → {"type": "frame", "data": "<base64 jpg>"}
               → {"type": "voice", "text": "..."}
               → {"type": "navigate", "destination": "..."}
    服务端推送 → {"type": "speak", "text": "...", "style": "..."}
               → {"type": "status", ...}
    """
    await ws.accept()
    logger.info("WebSocket客户端连接")

    # 持续推送导航指令
    push_task = asyncio.create_task(_push_navigation(ws))

    try:
        while True:
            raw = await ws.receive_text()
            try:
                msg = json.loads(raw)
                await _handle_ws_message(msg, ws)
            except json.JSONDecodeError:
                pass
    except WebSocketDisconnect:
        logger.info("WebSocket客户端断开")
    finally:
        push_task.cancel()


async def _handle_ws_message(msg: dict, ws: WebSocket):
    """处理WebSocket消息"""
    t = msg.get("type")

    if t == "gps":
        controller.nav._gps.inject(msg["lat"], msg["lon"])
        controller.state.latitude = msg["lat"]
        controller.state.longitude = msg["lon"]

    elif t == "frame":
        # 解码图像帧并注入视觉模块
        try:
            img_data = base64.b64decode(msg["data"])
            nparr = np.frombuffer(img_data, np.uint8)
            frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            if frame is not None:
                # 注入到视觉模块（绕过摄像头捕获）
                controller.vision._inject_frame(frame)
        except Exception as e:
            logger.debug(f"帧解码失败: {e}")

    elif t == "voice":
        # 处理语音指令
        controller._handle_voice_command(msg.get("text", ""))

    elif t == "navigate":
        controller.nav.set_destination(msg.get("destination", ""))

    elif t == "style":
        controller.state.voice_style = msg.get("style", "standard")


async def _push_navigation(ws: WebSocket):
    """持续推送导航更新"""
    last_instruction = ""
    while True:
        await asyncio.sleep(1.0)
        try:
            s = controller.state
            # 有新指令时推送
            if s.next_instruction != last_instruction:
                last_instruction = s.next_instruction
                await ws.send_text(json.dumps({
                    "type": "speak",
                    "text": s.next_instruction,
                    "style": s.voice_style
                }, ensure_ascii=False))

            # 紧急情况立即推送
            if s.obstacle_detected and s.obstacle_distance < config.obstacle_warn_distance:
                await ws.send_text(json.dumps({
                    "type": "speak",
                    "text": f"前方{s.obstacle_distance:.0f}米有障碍，请停步",
                    "style": "urgent",
                    "priority": True
                }, ensure_ascii=False))

            if not s.on_tactile_path:
                await ws.send_text(json.dumps({
                    "type": "speak",
                    "text": "偏离盲道，请向左调整",
                    "style": "urgent"
                }, ensure_ascii=False))

        except Exception:
            break


async def _run_controller(destination: str):
    """在后台运行控制器决策循环"""
    import threading
    # 在独立线程运行阻塞的控制器
    thread = threading.Thread(
        target=controller.start,
        args=(destination,),
        daemon=True
    )
    thread.start()


# ─── 前端页面 ────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def index():
    """返回内嵌HTML前端（手机PWA）"""
    with open("ariadne_frontend.html", encoding="utf-8") as f:
        return f.read()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8765)

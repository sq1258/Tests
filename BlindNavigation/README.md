# ARIADNE - 盲人智能导航系统
**Adaptive Road Intelligence and Acoustic Direction Navigation Engine**

---

## 项目简介

ARIADNE 是一套面向视觉障碍人士的智能导航系统，通过摄像头感知环境、接入百度/高德导航API规划路线，结合本地轻量AI模型，以语音方式引导用户沿盲道安全行走。

---

## 文件结构

```
BlindNavigation/
├── ariadne_main.py       # 主控制器：协调所有模块
├── ariadne_nav.py        # 导航模块：百度/高德API + GPS
├── ariadne_vision.py     # 视觉模块：盲道检测 + 障碍识别
├── ariadne_voice.py      # 语音模块：ASR输入 + TTS输出
├── ariadne_llm.py        # LLM引擎：指令润色 + 场景理解
├── ariadne_web.py        # Web服务：FastAPI + WebSocket
├── ariadne_frontend.html # 手机PWA前端界面
├── config.json           # 配置文件（填入API Key）
├── requirements.txt      # Python依赖
└── models/               # 模型文件目录（需手动下载）
```

---

## 快速开始

### 1. 配置 API Key

编辑 `config.json`，填入：
- `baidu_ak`：[百度地图开放平台](https://lbsyun.baidu.com/) 申请的 AK
- `amap_key`：[高德开放平台](https://lbs.amap.com/) 申请的 Key

### 2. 安装依赖

```bash
# 树莓派/Ubuntu
sudo apt install espeak-ng mpg123 python3-pip -y

# Python依赖
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

### 3. 安装Ollama并下载模型（可选，提升指令自然度）

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama pull qwen2.5:3b       # 语言模型（~2GB）
ollama pull llava:7b          # 视觉模型（可选，~4GB）
```

### 4. 下载Vosk中文语音识别模型

```bash
mkdir -p models
cd models
wget https://alphacephei.com/vosk/models/vosk-model-cn-0.22.zip
unzip vosk-model-cn-0.22.zip
```

### 5. 运行

**方式A：树莓派/PC 本地运行（含摄像头和扬声器）**
```bash
python ariadne_main.py
# 启动后语音提示"请说出目的地"
```

**方式B：Web服务 + 手机浏览器访问**
```bash
pip install fastapi uvicorn
uvicorn ariadne_web:app --host 0.0.0.0 --port 8765
# 手机浏览器访问 http://<树莓派IP>:8765
```

---

## 各平台部署方案

### 树莓派（推荐原型验证）

| 硬件推荐 | 规格 |
|---------|------|
| 树莓派5 4GB | 运行Qwen2.5:3b约2s/次 |
| USB广角摄像头 | 120°FOV，覆盖脚前方 |
| USB GPS模块 | u-blox NEO-6M，gpsd接入 |
| 骨传导耳机 | 3.5mm输出，不遮挡环境声 |
| 振动马达 | GPIO控制，方向提示 |
| 18650电池组 | 5000mAh可用约4小时 |

```bash
# 安装gpsd
sudo apt install gpsd gpsd-clients
sudo gpsd /dev/ttyUSB0 -F /var/run/gpsd.sock
```

### Android APK（推荐正式产品）

使用 **Kivy + Buildozer** 打包：
```bash
pip install kivy buildozer
buildozer init
# 编辑 buildozer.spec 添加权限：
# android.permissions = CAMERA, RECORD_AUDIO, ACCESS_FINE_LOCATION, INTERNET
buildozer android debug     # 生成debug APK
buildozer android release   # 生成release APK
```

或使用 **BeeWare（Briefcase）**：
```bash
pip install briefcase
briefcase create android
briefcase build android
briefcase run android
```

### 手机PWA（零安装，快速验证）

启动Web服务后，手机浏览器访问并"添加到主屏幕"，即可获得接近原生App的体验。

---

## AI模型选型建议

### 语言模型（LLM）

| 模型 | 大小 | 树莓派5速度 | 推荐场景 |
|-----|------|-----------|---------|
| qwen2.5:3b | 2.0GB | ~2s | 默认推荐 |
| llama3.2:3b | 2.0GB | ~2s | 英文更好 |
| qwen2.5:1.5b | 1.1GB | ~1s | 资源紧张 |
| phi3:mini | 2.2GB | ~2s | 指令遵循好 |

### 视觉模型（目标检测）

| 模型 | 大小 | 树莓派5速度 | 推荐场景 |
|-----|------|-----------|---------|
| YOLOv8n ONNX | 6MB | ~200ms | 默认推荐 |
| YOLOv8n-int8 | 3MB | ~150ms | 最优化版本 |
| MobileNetV3 | 5MB | ~100ms | 超轻量备选 |

### TTS引擎

| 引擎 | 延迟 | 音质 | 离线 |
|-----|-----|------|------|
| espeak-ng | <50ms | 一般 | 是 |
| edge-tts | ~500ms | 极好 | 否（需网络）|
| Coqui TTS | ~1s | 好 | 是（需GPU）|

---

## 语音风格自适应说明

系统会分析用户的语音指令，自动调整播报风格：
- 用户说话语速快 → 系统也加快语速
- 用户说"说慢点" → 切换为慢速模式
- 用户说"温柔点" → 切换为温柔语气
- 紧急状况（障碍物） → 强制切换紧急模式

---

## 盲道检测原理

1. **颜色检测**：识别黄色/米黄色触觉铺装（HSV颜色空间）
2. **纹理分析**：检测盲道条纹图案（Gabor滤波器）
3. **区域判断**：检测画面下半部中央区域是否覆盖率足够
4. **偏离提醒**：覆盖率低于15%时触发语音警报

---

## 隐私说明

- 摄像头图像仅在本地处理，不上传云端
- 语音识别使用Vosk本地模型，不发送语音数据
- GPS数据仅用于本地导航计算
- 仅导航API请求（百度/高德）会发送坐标信息

# 苹果风格日历系统

一个模仿苹果 UI 界面的日历应用，支持事件管理、多视图切换（月/周/日）、分类标签等功能。

## 功能特性

- ✅ 月/周/日视图切换
- ✅ 新增/编辑/删除事件
- ✅ 多日程分类（工作/生活/学习/娱乐/社交）
- ✅ 时间轴展示（周视图和日视图）
- ✅ 本地存储（刷新后数据不丢失）
- ✅ 备注功能

## 运行方式

### 方式一：直接在浏览器中打开

直接用浏览器打开 `index.html` 文件即可。

### 方式二：打包成 Windows 可执行文件（.exe）

#### 前置要求
- 安装 Node.js（建议 16+ 版本）
- 安装 npm（通常随 Node.js 一起安装）

#### 打包步骤

1. **安装依赖**
   ```bash
   npm install
   ```

2. **开发模式运行（可选，用于测试）**
   ```bash
   npm start
   ```

3. **打包成 Windows 安装包**
   ```bash
   npm run build:win
   ```

   打包完成后，安装包会在 `dist` 目录下，文件名为 `苹果风格日历 Setup x.x.x.exe`

4. **运行安装包**
   - 双击安装包进行安装
   - 安装完成后可以在开始菜单或桌面快捷方式启动应用

### 方式三：打包成 Android APK

#### 前置要求
- 安装 Node.js（建议 16+ 版本）
- 安装 Android Studio 和 Android SDK
- 配置 Android 环境变量（ANDROID_HOME）

#### 打包步骤

1. **安装 Capacitor CLI**
   ```bash
   npm install -g @capacitor/cli
   ```

2. **安装 Capacitor 核心包**
   ```bash
   npm install @capacitor/core @capacitor/cli @capacitor/android
   ```

3. **初始化 Android 项目**
   ```bash
   npx cap add android
   ```

4. **同步文件到 Android 项目**
   ```bash
   npx cap sync
   ```

5. **在 Android Studio 中打开项目**
   ```bash
   npx cap open android
   ```

6. **在 Android Studio 中打包 APK**
   - 打开 Android Studio
   - 等待 Gradle 同步完成
   - 点击菜单：`Build` → `Build Bundle(s) / APK(s)` → `Build APK(s)`
   - 或者点击菜单：`Build` → `Generate Signed Bundle / APK`（用于发布版本）

7. **安装 APK**
   - 打包完成后，APK 文件位于：`android/app/build/outputs/apk/debug/app-debug.apk`
   - 将 APK 传输到 Android 设备并安装

## 项目结构

```
Calendar/
├── index.html          # 主 HTML 文件
├── styles.css          # 样式文件
├── script.js           # 主要逻辑
├── package.json        # Node.js 依赖配置
├── electron-main.js    # Electron 主进程文件
├── capacitor.config.json # Capacitor 配置
└── README.md           # 说明文档
```

## 注意事项

### Windows 打包
- 首次打包可能需要下载 Electron 二进制文件，请确保网络畅通
- 如果遇到杀毒软件误报，这是正常现象（因为 Electron 打包的应用会被一些杀毒软件标记），可以添加信任

### Android 打包
- 确保 Android SDK 已正确安装和配置
- 如果遇到权限问题，需要在 `android/app/src/main/AndroidManifest.xml` 中添加相应权限
- 建议使用 Android Studio 的签名配置来生成发布版本的 APK

## 技术栈

- **前端**：原生 HTML/CSS/JavaScript
- **Windows 打包**：Electron
- **Android 打包**：Capacitor

## 许可证

MIT License





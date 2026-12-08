# 打包说明

## Windows 可执行文件打包

### 快速开始

1. **安装 Node.js**
   - 访问 https://nodejs.org/ 下载并安装 Node.js（建议 LTS 版本）

2. **打开命令行，进入项目目录**
   ```bash
   cd C:\Users\ASUS\Desktop\AITest\Calendar
   ```

3. **安装依赖**
   ```bash
   npm install
   ```

4. **测试运行（可选）**
   ```bash
   npm start
   ```
   这会打开一个 Electron 窗口，你可以测试应用是否正常运行。

5. **打包成安装包**
   ```bash
   npm run build:win
   ```

6. **找到安装包**
   - 打包完成后，在 `dist` 目录下找到 `苹果风格日历 Setup x.x.x.exe`
   - 这个就是 Windows 安装包，可以分发给其他人使用

### 图标文件（可选）

如果你想自定义应用图标：
1. 准备一个 `.ico` 格式的图标文件（256x256 像素）
2. 将文件命名为 `icon.ico` 并放到 `build` 目录下
3. 如果没有 `build` 目录，请创建一个

## Android APK 打包

### 前置准备

1. **安装 Node.js**（同上）

2. **安装 Android Studio**
   - 访问 https://developer.android.com/studio 下载并安装
   - 安装时选择 Android SDK、Android SDK Platform、Android Virtual Device

3. **配置环境变量**（Windows）
   - 右键"此电脑" → 属性 → 高级系统设置 → 环境变量
   - 新建系统变量：
     - 变量名：`ANDROID_HOME`
     - 变量值：`C:\Users\你的用户名\AppData\Local\Android\Sdk`（根据实际安装路径调整）
   - 在 Path 中添加：
     - `%ANDROID_HOME%\platform-tools`
     - `%ANDROID_HOME%\tools`

### 打包步骤

1. **安装 Capacitor CLI**
   ```bash
   npm install -g @capacitor/cli
   ```

2. **安装 Capacitor 依赖**
   ```bash
   npm install @capacitor/core @capacitor/android
   ```

3. **初始化 Android 项目**
   ```bash
   npx cap add android
   ```

4. **同步文件**
   ```bash
   npx cap sync
   ```

5. **在 Android Studio 中打开**
   ```bash
   npx cap open android
   ```

6. **在 Android Studio 中打包**
   - 等待 Gradle 同步完成（首次可能需要下载依赖，需要时间）
   - 点击菜单：`Build` → `Build Bundle(s) / APK(s)` → `Build APK(s)`
   - 等待构建完成

7. **找到 APK 文件**
   - 构建完成后，APK 位于：
     `android/app/build/outputs/apk/debug/app-debug.apk`
   - 将这个文件传输到 Android 设备并安装

### 生成签名 APK（用于发布）

1. 在 Android Studio 中，点击：`Build` → `Generate Signed Bundle / APK`
2. 选择 APK
3. 创建或选择密钥库（Key Store）
4. 填写签名信息
5. 选择构建类型（release）
6. 完成构建

## 常见问题

### Windows 打包问题

**Q: 打包时提示找不到 electron-builder**
- A: 运行 `npm install` 确保所有依赖已安装

**Q: 杀毒软件报毒**
- A: 这是 Electron 打包应用的常见情况，可以添加信任或使用代码签名证书

**Q: 打包后的文件很大（100MB+）**
- A: 这是正常的，Electron 应用包含了 Chromium 浏览器内核

### Android 打包问题

**Q: 提示找不到 ANDROID_HOME**
- A: 检查环境变量是否正确配置，重启命令行窗口后再试

**Q: Gradle 同步失败**
- A: 检查网络连接，可能需要配置代理或使用国内镜像

**Q: 构建 APK 时提示权限错误**
- A: 检查 `android/app/src/main/AndroidManifest.xml` 中的权限配置

**Q: 安装到设备后无法打开**
- A: 检查设备是否允许安装未知来源的应用，在设置中开启"允许安装未知应用"

## 技术支持

如果遇到问题，可以：
1. 查看控制台错误信息
2. 检查 Node.js 和 Android SDK 版本是否兼容
3. 参考 Electron 和 Capacitor 官方文档





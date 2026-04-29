#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
智能坐姿矫正与专注度分析系统
================================

功能说明：
- 使用 OpenCV 和 MediaPipe 实时捕捉面部关键点和身体骨骼姿态
- 计算眼部纵横比 (EAR) 和头部欧拉角识别疲劳状态和不良坐姿
- 评估专注时长与分心频率
- PyQt5 构建可视化界面
- 异常时触发语音提醒
- 生成每日健康报告

作者: Solo Coder
日期: 2026-04-29
"""

import sys
import os

def check_dependencies():
    missing_packages = []
    
    required_packages = [
        ("cv2", "opencv-python"),
        ("mediapipe", "mediapipe"),
        ("PyQt5", "PyQt5"),
        ("numpy", "numpy"),
    ]
    
    for module_name, package_name in required_packages:
        try:
            __import__(module_name)
        except ImportError:
            missing_packages.append(package_name)
    
    optional_packages = [
        ("pyttsx3", "pyttsx3"),
    ]
    
    for module_name, package_name in optional_packages:
        try:
            __import__(module_name)
        except ImportError:
            print(f"警告: 可选依赖 {package_name} 未安装，语音功能可能无法使用")
    
    if missing_packages:
        print("错误: 以下必需的依赖包未安装:")
        for pkg in missing_packages:
            print(f"  - {pkg}")
        print("\n请运行以下命令安装依赖:")
        print(f"  pip install {' '.join(missing_packages)}")
        return False
    
    return True


def main():
    print("=" * 60)
    print("智能坐姿矫正与专注度分析系统")
    print("=" * 60)
    print()
    
    if not check_dependencies():
        input("\n按回车键退出...")
        sys.exit(1)
    
    from PyQt5.QtWidgets import QApplication
    from PyQt5.QtGui import QFont
    
    app = QApplication(sys.argv)
    
    app.setStyle("Fusion")
    font = QFont("Microsoft YaHei", 9)
    app.setFont(font)
    
    from ui import MainWindow
    
    window = MainWindow()
    window.show()
    
    print("系统已启动，摄像头正在初始化...")
    print()
    print("使用说明:")
    print("1. 点击 '开始' 按钮启动检测")
    print("2. 系统将实时监测您的坐姿和专注状态")
    print("3. 检测到异常时会发出语音提醒")
    print("4. 点击 '报告' 生成每日健康报告")
    print()
    print("=" * 60)
    
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()

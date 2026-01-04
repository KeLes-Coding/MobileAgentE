import os
import time
import subprocess
import uuid
from PIL import Image
from time import sleep

def get_screenshot(adb_path, local_save_path="./screenshot/screenshot.jpg"):
    # 1. 确保目标目录存在
    if os.path.dirname(local_save_path) != "":
        os.makedirs(os.path.dirname(local_save_path), exist_ok=True)

    # 2. 生成唯一的临时文件名 (避免多线程冲突)
    # 比如: ./screenshot/temp_a1b2c3d4.png
    unique_id = uuid.uuid4().hex[:8]
    if os.path.dirname(local_save_path) != "":
        temp_png_path = os.path.join(os.path.dirname(local_save_path), f"temp_{unique_id}.png")
    else:
        temp_png_path = f"temp_{unique_id}.png"

    device_temp_path = "/sdcard/screenshot.png"

    # 3. ADB 截图命令
    # 注意：device_temp_path 在不同设备上是隔离的，所以设备端路径可以固定
    command = f"{adb_path} shell rm {device_temp_path}"
    subprocess.run(command, capture_output=True, text=True, shell=True)
    time.sleep(0.5)
    
    command = f"{adb_path} shell screencap -p {device_temp_path}"
    subprocess.run(command, capture_output=True, text=True, shell=True)
    time.sleep(0.5)
    
    # 4. Pull 到唯一的临时路径
    command = f"{adb_path} pull {device_temp_path} {temp_png_path}"
    subprocess.run(command, capture_output=True, text=True, shell=True)
    
    # 5. 转换格式并保存到最终路径
    try:
        if os.path.exists(temp_png_path):
            image = Image.open(temp_png_path)
            image.convert("RGB").save(local_save_path, "JPEG")
            image.close()
            os.remove(temp_png_path) # 删除临时文件
    except Exception as e:
        print(f"Error processing screenshot: {e}")

def start_recording(adb_path):
    print("Remove existing screenrecord.mp4")
    # 设备端路径无需修改，adb -s 会区分设备
    command = adb_path + " shell rm /sdcard/screenrecord.mp4"
    subprocess.run(command, capture_output=True, text=True, shell=True)
    print("Start!")
    command = adb_path + " shell screenrecord /sdcard/screenrecord.mp4"
    process = subprocess.Popen(command, shell=True)
    return process

def end_recording(adb_path, output_recording_path):
    print("Stopping recording...")
    stop_command = adb_path + " shell pkill -SIGINT screenrecord"
    subprocess.run(stop_command, capture_output=True, text=True, shell=True)
    sleep(1)
    
    print("Pulling recorded file from device...")
    # 确保输出目录存在
    if os.path.dirname(output_recording_path) != "":
        os.makedirs(os.path.dirname(output_recording_path), exist_ok=True)
        
    pull_command = f"{adb_path} pull /sdcard/screenrecord.mp4 {output_recording_path}"
    subprocess.run(pull_command, capture_output=True, text=True, shell=True)
    print(f"Recording saved to {output_recording_path}")

def save_screenshot_to_file(adb_path, file_path="screenshot.png"):
    # 此函数逻辑与 get_screenshot 类似，主要是用于保存原子操作的截图
    # 建议保留，但确保 file_path 是唯一的（调用方负责）
    local_file = file_path
    if os.path.dirname(local_file) != "":
        os.makedirs(os.path.dirname(local_file), exist_ok=True)

    device_file = "/sdcard/screenshot.png"
    
    try:
        command = adb_path + f" shell rm {device_file}"
        subprocess.run(command, capture_output=True, text=True, shell=True)
        time.sleep(0.5)

        result = subprocess.run(f"{adb_path} shell screencap -p {device_file}", capture_output=True, text=True, shell=True)
        time.sleep(0.5)
        
        result = subprocess.run(f"{adb_path} pull {device_file} {local_file}", capture_output=True, text=True, shell=True)
        time.sleep(0.5)
        
        subprocess.run(f"{adb_path} shell rm {device_file}", capture_output=True, text=True, shell=True)
        
        # print(f"\tAtomic Operation Screenshot saved to {local_file}")
        return local_file
    
    except Exception as e:
        print(str(e))
        return None

# 其他 atomic actions (tap, type 等) 不需要修改，因为它们只依赖 adb_path
def tap(adb_path, x, y):
    command = adb_path + f" shell input tap {x} {y}"
    subprocess.run(command, capture_output=True, text=True, shell=True)

def type(adb_path, text):
    text = text.replace("\\n", "_").replace("\n", "_")
    for char in text:
        if char == ' ':
            command = adb_path + f" shell input text %s"
            subprocess.run(command, capture_output=True, text=True, shell=True)
        elif char == '_':
            command = adb_path + f" shell input keyevent 66"
            subprocess.run(command, capture_output=True, text=True, shell=True)
        elif 'a' <= char <= 'z' or 'A' <= char <= 'Z' or char.isdigit():
            command = adb_path + f" shell input text {char}"
            subprocess.run(command, capture_output=True, text=True, shell=True)
        elif char in '-.,!?@\'°/:;()':
            command = adb_path + f" shell input text \"{char}\""
            subprocess.run(command, capture_output=True, text=True, shell=True)
        else:
            command = adb_path + f" shell am broadcast -a ADB_INPUT_TEXT --es msg \"{char}\""
            subprocess.run(command, capture_output=True, text=True, shell=True)

def enter(adb_path):
    command = adb_path + f" shell input keyevent KEYCODE_ENTER"
    subprocess.run(command, capture_output=True, text=True, shell=True)

def swipe(adb_path, x1, y1, x2, y2):
    command = adb_path + f" shell input swipe {x1} {y1} {x2} {y2} 500"
    subprocess.run(command, capture_output=True, text=True, shell=True)

def back(adb_path):
    command = adb_path + f" shell input keyevent 4"
    subprocess.run(command, capture_output=True, text=True, shell=True)

def home(adb_path):
    command = adb_path + f" shell input keyevent KEYCODE_HOME"
    subprocess.run(command, capture_output=True, text=True, shell=True)

def switch_app(adb_path):
    command = adb_path + f" shell input keyevent KEYCODE_APP_SWITCH"
    subprocess.run(command, capture_output=True, text=True, shell=True)
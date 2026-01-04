import os
import json
import time
import argparse
import subprocess
import threading
import re
from queue import Queue

# 导入 MobileAgentE 的核心组件
# 注意：请确保 inference_agent_E.py 已经按照上一轮建议修改，支持 adb_path 和 perceptor 参数
from inference_agent_E import run_single_task, Perceptor, DEFAULT_PERCEPTION_ARGS

# 解析命令行参数
parser = argparse.ArgumentParser(description="Batch run Mobile-Agent-E on multiple devices")
parser.add_argument("--task_dir", type=str, default="task_list", help="Path to the task_list directory")
parser.add_argument("--adb_binary", type=str, default="adb", help="Path to adb executable")
parser.add_argument("--log_dir", type=str, default="logs/mobile_agent_E_benchmark")
parser.add_argument("--max_itr", type=int, default=30, help="Max iterations per task")
parser.add_argument("--screenrecord", action="store_true", help="Enable screen recording")
args = parser.parse_args()

# ======================= ✅ 环境清理函数 ✅ =======================
def clear_background_apps(serial, adb_binary):
    """
    清理指定设备上的所有非核心应用数据。
    """
    # print(f"🧹 [Device: {serial}] Cleaning background apps...")
    adb_command_base = [adb_binary, "-s", serial, "shell"]

    SAFE_PACKAGES_REGEX = [
        r"^com\.android\.adbkeyboard$", 
        r"^com\.android\.systemui$", 
        r"^com\.android\.settings$", 
        r".*launcher.*", 
        r"^com\.google\.android\.gms$", 
        r"^com\.android\.vending$", 
        r"^android$",
        r"^com\.google\.android\.inputmethod\.latin$",
        r"^com\.android\.inputmethod\.latin$"
    ]

    try:
        # 1. 获取所有包名
        list_packages_cmd = adb_command_base + ["pm", "list", "packages"]
        result = subprocess.run(list_packages_cmd, capture_output=True, text=True, check=True, encoding='utf-8', errors='ignore')
        packages_output = result.stdout.strip()
        all_packages = [line.split(":")[-1].strip() for line in packages_output.splitlines() if line.startswith("package:")]
    except Exception as e:
        print(f"⚠️ [Device: {serial}] Error fetching packages: {e}")
        return

    for package_name in all_packages:
        if not package_name: continue
        is_safe = any(re.search(pattern, package_name) for pattern in SAFE_PACKAGES_REGEX)
        if is_safe: continue

        try:
            subprocess.run(adb_command_base + ["am", "force-stop", package_name], capture_output=True, timeout=5)
            # 根据需求决定是否 pm clear，这里仅 force-stop 比较安全，pm clear 会清除登录状态
            # subprocess.run(adb_command_base + ["pm", "clear", package_name], capture_output=True, timeout=10)
        except Exception:
            pass 

# ======================= 辅助函数 =======================

def get_connected_devices():
    result = subprocess.run([args.adb_binary, "devices"], capture_output=True, text=True)
    devices = []
    for line in result.stdout.splitlines()[1:]:
        parts = line.split()
        if len(parts) >= 2 and parts[1] == "device":
            devices.append(parts[0])
    return devices

def load_tasks(task_dir):
    """
    加载 Mobile-Agent-E 格式的任务 (L1/L2/L3 文件夹结构)
    """
    tasks = []
    # 遍历 L1, L2, L3 等文件夹
    for root, dirs, files in os.walk(task_dir):
        for file_name in files:
            if file_name.endswith(".json"):
                file_path = os.path.join(root, file_name)
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                        
                        # 适配你的数据格式: {"Task": "...", "Task_ID": "...", "level": 3}
                        instruction = data.get("Task", "")
                        task_id = data.get("Task_ID", os.path.splitext(file_name)[0])
                        level = data.get("level", "Unknown")
                        
                        # 你的数据中 level 可能是 int 3，也可能是 "3"
                        if isinstance(level, int):
                            level = f"L{level}"
                        elif not str(level).startswith("L"):
                            level = f"L{level}"

                        if instruction:
                            tasks.append({
                                "id": str(task_id),
                                "instruction": instruction,
                                "level": level,
                                "file_path": file_path,
                                "raw_data": data # 保留原始数据以备评测使用
                            })
                except Exception as e:
                    print(f"Error loading {file_path}: {e}")
    
    # 简单的按 ID 排序
    tasks.sort(key=lambda x: str(x['id']))
    return tasks

# ======================= 工作线程 =======================

def device_worker(device_serial, task_queue, shared_perceptor):
    print(f"🚀 Device {device_serial} ready.")
    
    # 构造该设备的 ADB 命令前缀
    device_adb_path = f"{args.adb_binary} -s {device_serial}"
    
    while not task_queue.empty():
        try:
            task = task_queue.get_nowait()
        except Queue.Empty:
            break

        # 1. 检查日志是否已存在 (跳过已完成)
        # MobileAgentE 的日志结构通常是 log_dir/run_name/task_id/steps.json
        # 这里我们将 run_name 设置为 level (例如 "L1")
        task_run_name = task['level']
        task_log_dir = os.path.join(args.log_dir, task_run_name, task['id'])
        
        if os.path.exists(os.path.join(task_log_dir, "steps.json")):
             print(f"⏭️ [{device_serial}] Skipping {task['id']} (Already exists)")
             task_queue.task_done()
             continue

        # 2. 清理后台
        clear_background_apps(device_serial, args.adb_binary)
        
        print(f"📱 [{device_serial}] Start Task: {task['id']} (Level: {task['level']})")
        
        try:
            # 3. 运行 Mobile-Agent-E
            # 注意：这里调用的是 inference_agent_E.py 中的 run_single_task
            # 必须确保 run_single_task 接受 adb_path 和 perceptor 参数
            run_single_task(
                instruction=task['instruction'],
                run_name=task_run_name,
                task_id=task['id'],
                log_root=args.log_dir,
                perceptor=shared_perceptor,     # 传入共享的感知器
                adb_path=device_adb_path,       # 传入绑定设备的 ADB 命令
                max_itr=args.max_itr,
                perception_args=DEFAULT_PERCEPTION_ARGS,
                screenrecord=args.screenrecord,
                overwrite_log_dir=True # 因为我们在前面已经手动检查过存在性了
            )
            
            # 4. 简单的结果验证 (如果需要)
            # MobileAgentE 主要是执行，验证通常需要后处理 steps.json
            # 如果你有 verify_agent，可以在这里读取 steps.json 的最后状态进行验证

        except Exception as e:
            import traceback
            traceback.print_exc()
            print(f"❌ [{device_serial}] Failed Task {task['id']}: {e}")
        finally:
            task_queue.task_done()
            # 任务结束后回到桌面，避免影响下一个任务
            subprocess.run(f"{device_adb_path} shell input keyevent KEYCODE_HOME", shell=True)
            time.sleep(2)

    print(f"💤 Device {device_serial} finished jobs.")

# ======================= 主函数 =======================
def main():
    if not os.path.exists(args.log_dir):
        os.makedirs(args.log_dir)

    devices = get_connected_devices()
    if not devices:
        print("No Android devices found via ADB!")
        return
    print(f"Found {len(devices)} devices: {devices}")

    tasks = load_tasks(args.task_dir)
    print(f"Loaded {len(tasks)} tasks.")

    task_queue = Queue()
    for task in tasks:
        task_queue.put(task)

    # ✅ 初始化共享感知器
    # 只需要初始化一次，所有线程共享模型，节省显存
    # 这里传入默认的 "adb" 即可，因为实际调用时会传入 device_adb_path 覆盖它
    print("🧠 Initializing Shared Perceptor (Loading Models)...")
    shared_perceptor = Perceptor(adb_path=args.adb_binary)
    print("✅ Perceptor Ready.")

    threads = []
    for serial in devices:
        # 将 shared_perceptor 传递给 worker
        t = threading.Thread(target=device_worker, args=(serial, task_queue, shared_perceptor))
        t.start()
        threads.append(t)

    for t in threads:
        t.join()

    print("All tasks completed.")

if __name__ == "__main__":
    main()
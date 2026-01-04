#!/bin/bash

# 确保在脚本所在目录执行 (假设脚本在 Mobile-Agent-E 根目录)
cd "$(dirname "$0")"

# ================= 配置区域 =================

# 1. 核心推理模型配置 (适配你的 Zenmux API)
# Mobile-Agent-E 使用 "OpenAI" 格式的客户端
export BACKBONE_TYPE="OpenAI"
export OPENAI_API_KEY=""
# 注意：inference_chat 使用 requests 直接请求，所以需要完整的 URL
export OPENAI_API_URL="https://zenmux.ai/api/v1/chat/completions"
# 指定你要使用的模型
export REASONING_MODEL="google/gemini-3-flash-preview"

# 2. 感知模型配置 (图标描述)
export QWEN_API_URL="https://zenmux.ai/api/v1/chat/completions"
export QWEN_API_KEY=""

# 3. ADB 路径
export ADB_PATH="adb"

# ================= 启动评测 =================

echo "🚀 Starting Mobile-Agent-E Benchmark..."
echo "Model: $REASONING_MODEL"
echo "API URL: $OPENAI_API_URL"

# 使用我们之前编写的 run_benchmark.py
# task_dir 请根据你实际存放 task_list 的位置修改 (例如 ../task_list 或 ./task_list)
python run_benchmark.py \
    --task_dir "./task_list" \
    --adb_binary "$ADB_PATH" \
    --log_dir "./benchmark_results" \
    --max_itr 30 \
    --screenrecord
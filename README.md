# Simple AI Agent

一个用 Python 实现的命令行 AI 助手，用于学习多轮对话和模型工具调用。可以通过 Ollama 运行本地模型，也可以通过 OpenAI Python SDK 连接 DeepSeek。Ollama 入口提供文件读取和字符串哈希计算工具。

## 安装依赖

准备 Python 3.13 或更高版本和 uv，在项目根目录执行以下命令。uv 会根据 `uv.lock` 创建或更新虚拟环境 `.venv`。

```bash
uv sync --locked
```

## 运行本地模型

安装并启动 Ollama，确保服务地址为 `http://localhost:11434`。用 `ollama list` 查看已安装的模型，选择支持工具调用的模型。以下以 `qwen3:8b` 为例，已下载时可跳过第一行。

```bash
ollama pull qwen3:8b
uv run ollama_local.py qwen3:8b
```

可以输入“计算字符串 hello 的 SHA-256 值”来试用工具。输入 `/exit` 退出。

## 运行 DeepSeek

在当前终端设置自己的 API 密钥，再启动对话。

```bash
export DEEPSEEK_API_KEY="替换为你的密钥"
uv run openai_api_main.py
```

输入 `clear` 清空对话历史，输入 `exit` 或 `quit` 退出。

import os
import json

from datetime import datetime

from openai import APIError, OpenAI
from requests.exceptions import RequestException

tools = [
    {
        "type": "function",
        "name": "get_date",
        "description": "Get the current date",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "type": "function",
        "name": "get_weather",
        "description": "Get weather for a city and date.",
        "parameters": {
            "type": "object",
            "properties": {
                "location": {"type": "string", "description": "The city name"},
                "date": {
                    "type": "string",
                    "description": "The date in YYYY-MM-DD format",
                },
            },
            "required": ["location", "date"],
        },
    },
]


def get_date():
    return datetime.now().strftime("%Y-%m-%d")


def get_weather(location, date):
    import requests
    api_key = os.getenv("DEEPSEEK_API_KEY")
    response = requests.post(
        "https://api.deepseek.com/v1/tools/search",
        headers={
            "Authorization": "Bearer {token}".format(token=api_key),
        },
        json={
            "query": f"查找{location},{date}的天气概况,可以从搜索引擎上获取简要提示。主要获取当天最高温、最低温、主要天气",
            "count": 1,
            "need_content": False,
        },
        timeout=15,
    )
    response.raise_for_status()

    results = response.json()["results"]
    if not results:
        return f"未找到{location}在{date}的天气信息。"

    result = results[0]
    print(result["title"], result["url"])
    print(result["summary"])
    return result["summary"]


TOOL_CALL_MAP = {
    "get_date": get_date,
    "get_weather": get_weather,
}


def main():
    api_key = os.getenv("DEEPSEEK_API_KEY")
    if not api_key:
        raise SystemExit("请先设置环境变量 DEEPSEEK_API_KEY。")

    client = OpenAI(api_key=api_key, base_url="https://api.deepseek.com/")
    messages = [{"role": "system", "content": "You are a helpful assistant"}]

    print("开始聊天，输入 exit 退出，输入 clear 清空对话历史。")
    while True:
        try:
            user_input = input("\n你：").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n再见！")
            break

        if not user_input:
            continue
        if user_input.lower() in {"exit", "quit"}:
            print("再见！")
            break
        if user_input.lower() == "clear":
            del messages[1:]
            print("对话历史已清空。")
            continue

        turn_start = len(messages)
        messages.append({"role": "user", "content": user_input})
        while True:
            try:
                response = client.responses.create(
                    model="deepseek-flash",
                    tools=tools,
                    input=messages,
                    reasoning={"effort": "high"},
                )
            except APIError as exc:
                del messages[turn_start:]
                print(f"请求失败：{exc}")
                break

            if response.status != "completed":
                del messages[turn_start:]
                print(f"请求未完成：{response.status}")
                break

            # DeepSeek 不保存会话，下一次请求需带上完整历史。
            messages.extend(response.output)
            tool_calls = [item for item in response.output if
                item.type == "function_call"]

            if not tool_calls:
                print(f"\n助手：{response.output_text}")
                break

            for call in tool_calls:
                try:
                    tool_function = TOOL_CALL_MAP[call.name]
                    tool_result = tool_function(**json.loads(call.arguments))
                except (KeyError, ValueError, TypeError, RequestException) as exc:
                    tool_result = f"工具执行失败：{exc}"

                print(f"\n{call.name} 调用结果：{tool_result}")
                messages.append({
                    "type": "function_call_output",
                    "call_id": call.call_id,
                    "output": tool_result,
                })


if __name__ == "__main__":
    main()

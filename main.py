import os
import json

from datetime import datetime
from urllib import request

from openai import APIError, OpenAI

tools = [
    {
        "type": "function",
        "function": {
            "name": "get_date",
            "description": "Get the current date",
            "parameters": {"type": "object", "properties": {}},
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "Get weather of a location, the user should supply the location and date.",
            "parameters": {
                "type": "object",
                "properties": {
                    "location": {"type": "string", "description": "The city name"},
                    "date": {"type": "string", "description": "The date in format YYYY-mm-dd"},
                },
                "required": ["location", "date"],
            },
        }
    },
]


def get_date():
    return datetime.now().strftime("%Y-%m-%d")


def get_weather(location, date):
    import requests
    api_key = os.getenv("DEEPSEEK_API_KEY")
    response = requests.post("https://api.deepseek.com/v1/tools/search",
                             headers={
                                 "Authorization": "Bearer {token}".format(token=api_key),
                             },
                             json={"query": f"查找{location},{date}的天气概况,可以从搜索引擎上获取简要提示。主要获取当天最高温、最低温、主要天气",
                             "count": 1,
                             "need_content": False,
                                   }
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

        sub_turn = 1

        while True:

            # 每轮请求都发送历史消息和本轮的新问题。
            messages.append({"role": "user", "content": user_input})
            try:
                response = client.chat.completions.create(
                    model="deepseek-flash",
                    tools=tools,
                    messages=messages,
                    stream=False,
                    reasoning_effort="high",
                    extra_body={"thinking": {"type": "enabled"}},
                )
            except APIError as exc:
                messages.pop()  # 请求失败时撤回本轮问题，保持历史完整。
                print(f"请求失败：{exc}")
                continue

            messages.append(response.choices[0].message)
            reasoning_content = response.choices[0].message.reasoning_content
            content = response.choices[0].message.content
            tool_calls = response.choices[0].message.tool_calls

            print(f"\n第{sub_turn}轮：")
            print(f"\n思考：{reasoning_content}")
            print(f"\n助手：{content}")
            print(f"\n调用：{tool_calls}")

            if tool_calls is None:
                break

            for tool in tool_calls:
                tool_function = TOOL_CALL_MAP[tool.function.name]
                tool_result = tool_function(**json.loads(tool.function.arguments))
                print(f"\n调用结果：{tool_result}")
                messages.append({"role": "tool", "tool_call_id": tool.id, "content": tool_result})

            sub_turn += 1

            print()


if __name__ == "__main__":
    main()

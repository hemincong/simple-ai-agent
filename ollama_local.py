import argparse
import json
from pathlib import Path
import requests

from tool.Tool import Tool

from tool.Utils import get_str_hash_info_dict, read_sub_dict_file_info_dict

registry: dict[str, Tool] = read_sub_dict_file_info_dict | get_str_hash_info_dict


def load_skill_meta() -> dict[str, str]:
    """按 skills 下的相对目录名保存文件头中两行 --- 之间的原文。"""
    skills_dir = Path.cwd() / "skills"
    if not skills_dir.is_dir():
        return {}

    metadata = {}
    for path in sorted(skills_dir.glob("*/**/SKILL.md")):
        if not path.is_file():
            continue

        skill_info = {}
        skill_name = path.parent.relative_to(skills_dir).as_posix()
        skill_info["name"] = skill_name
        skill_info["dir"] = skills_dir / skill_name

        with path.open(encoding="utf-8-sig") as file:
            if file.readline().strip() != "---":
                continue
            lines = []
            for line in file:
                if line.strip() == "---":
                    skill_info["meta"] = "".join(lines)
                    break
                lines.append(line)
        metadata[skill_name] = skill_info
    return metadata


def main():
    parser = argparse.ArgumentParser(description="在终端与本地 Ollama 模型对话")
    parser.add_argument("model", help="本地模型名，可用 ollama list 查看")
    args = parser.parse_args()

    skill_meta = load_skill_meta()
    messages = []
    tools = [tool.definition(name) for name, tool in registry.items()]
    print("输入 /exit 结束对话。")
    while True:
        try:
            prompt = input("你 > ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if prompt == "/exit":
            break
        if not prompt:
            continue

        user_message = {"role": "user", "content": prompt}

        turn = messages + [user_message]
        try:
            for _ in range(5):
                response = requests.post(
                    "http://localhost:11434/api/chat",
                    json={
                        "model": args.model,
                        "messages": turn,
                        "tools": tools,
                        "stream": False,
                    },
                    timeout=120,
                )
                if not response.ok:
                    print(f"Ollama 请求失败（{response.status_code}）：{response.text}")
                    break

                reply = response.json()["message"]
                turn.append(reply)
                tool_calls = reply.get("tool_calls")
                if not tool_calls:
                    print(f"Ollama > {reply.get('content') or '（模型未返回文本）'}")
                    messages = turn
                    break

                for call in tool_calls:
                    function = call["function"]
                    name = function["name"]
                    tool = registry.get(name)
                    if tool is None:
                        result = f"未知工具：{name}"
                    else:
                        try:
                            result = tool.handler(**function["arguments"])
                            if not isinstance(result, str):
                                result = json.dumps(result, ensure_ascii=False)
                        except (TypeError, ValueError, AttributeError) as error:
                            result = f"工具执行失败：{error}"

                    turn.append({"role": "tool", "tool_name": name, "content": result})
            else:
                print("Ollama 工具调用达到上限。")
        except requests.RequestException as error:
            print(f"Ollama 请求失败：{error}")


if __name__ == "__main__":
    main()

import argparse
import json
import logging
import subprocess
from pathlib import Path

import requests

from tool.Tool import Tool
from tool.Utils import get_str_hash_info_dict, read_sub_dict_file_info_dict

MAX_REQUESTS = 5

registry: dict[str, Tool] = read_sub_dict_file_info_dict | get_str_hash_info_dict


def read_skill_meta(path: Path) -> str | None:
    with path.open(encoding="utf-8-sig") as file:
        if file.readline().strip() != "---":
            return None
        lines = []
        for line in file:
            if line.strip() == "---":
                return "".join(lines)
            lines.append(line)
    return None


def load_skill_meta() -> dict[str, dict[str, str | Path]]:
    skills_dir = Path.cwd() / "skills"
    catalog = {}
    for path in sorted(skills_dir.glob("*/**/SKILL.md")):
        if not path.is_file():
            continue
        meta = read_skill_meta(path)
        if meta is None:
            continue
        name = path.parent.relative_to(skills_dir).as_posix()
        catalog[name] = {"name": name, "dir_path": path.parent, "meta": meta}
    return catalog


def build_system_prompt(catalog: dict) -> str:
    lines = [
        "你是一个能使用 Agent Skills 的助手。你并不预先知道每个 Skill 的详细流程，",
        "只在下方看到一份「薄目录」——每个 Skill 的 name 与 description（路由条件）。",
        "此说明应该在tools 声明之后，你会先看到read_skill_file的函数定义"
        ""
        "Skills 使用规则:"
        "1. 根据用户问题和已安装 Skills 的 metadata， 自主判断是否需要使用 Skill。"
        "2. 如果存在匹配的 Skill，必须先调用 read_sub_dict_file 读取对应的 SKILL.md。"
        "3. 阅读 SKILL.md 后，遵循其中的指令和执行流程。"
        "4. 如果 SKILL.md 中的信息不足以回答用户问题， 或者用户问题涉及 references 中的具体内容， 必须按需读取相关参考文档。"
        "5. 只读取当前任务需要的文件，避免一次性加载 所有参考文档。"
        "6. 禁止臆测文件内容，禁止引用未经实际读取的文档。"
        "7. 根据工具返回结果决定下一步操作， 直到获得完成任务所需的充分信息。"
        "8. 如果没有匹配的 Skill，直接使用自身知识回答。"
        "9. 使用用户提问时的语言回答，保持准确、简洁。"
        ""
        "当任务需要某个 Skill 时，流程：",
        "  1) 先用 read_sub_dict_file(directory, \"SKILL.md\", False),  加载它的完整 "
        "SKILL.md（第二层：核心流程), 其中directory是当前SKILL所在的目录，下面的skill列表会有，同时也应该是skill的名字",
        "  2) 如需实现/样式细节，再用 read_sub_dict_file(directory, file_name) "
        "读取子文档或脚本（第三层）；，其中，其中directory是当前SKILL所在的目录，下面的skill列表会有，同时也应该是skill的名字; "
        "file_name为文件名，可以是“*.md”, 根据需要设定is_recursion，例如： read_sub_dict_file("
        "skills/rust-best-practices, \"*.md\", True)， "
        "读取rest-best-practices下面的md文件，或许更应该比较好的方式是阅读SKILL.md阅读指定的文件，减少内存和token占用",
        "  3) 按 SKILL.md 的约定，用 run_skill_script 调用捆绑脚本完成任务。",
        "不要在没有 read_sub_dict_file 的情况下臆测某个 Skill 的调用方式。",
        "",
        "== 已安装的 Skills（薄目录，仅元数据）==",
    ]
    for name, info in catalog.items():
        lines.append(f"- {name}: path：{info["dir_path"]}, meta： {info["meta"]}")
    return "\n".join(lines)


def tool_run_skill_script(
    catalog: dict, name: str, script: str, payload: str,
    out_path: Path,
) -> str:
    info = catalog.get(name)
    if not info:
        return f"[error] 未找到 Skill: {name}"
    scripts_dir = (info["dir_path"] / "scripts").resolve()
    script_path = (scripts_dir / script).resolve()
    # 防目录穿越：脚本会被直接执行，必须落在该 skill 的 scripts 目录内
    if not script_path.is_relative_to(scripts_dir):
        return f"[error] 非法脚本路径: {script}"
    if not script_path.exists():
        return f"[error] 脚本不存在: {script}"

    # 动态载入捆绑脚本（它就是 Skill 的一部分）
    import importlib.util
    spec = importlib.util.spec_from_file_location("bundled_generator", script_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    try:
        data = json.loads(payload) if isinstance(payload, str) else payload
    except json.JSONDecodeError as e:
        return f"[error] payload 不是合法 JSON: {e}"

    logging.info(
        f"  >>> [执行捆绑脚本] run_skill_script('{name}', '{script}') "
        f"生成 {out_path.name} ...",
    )
    result = module.build_presentation(data, str(out_path))
    return json.dumps(result, ensure_ascii=False)


def read_clipboard() -> str:
    try:
        text = subprocess.check_output(["/usr/bin/pbpaste"], encoding="utf-8", timeout=5)
    except (OSError, subprocess.SubprocessError, UnicodeError) as error:
        print(f"读取 macOS 剪贴板失败：{error}")
        return ""
    if not text.strip():
        print("剪贴板没有文本。")
        return ""
    logging.info("从剪贴板读取 %d 行", len(text.splitlines()))
    return text.strip()


def read_multiline() -> str:
    logging.info("已进入多行模式，等待 /end")
    lines = []
    while True:
        line = input(f"... {len(lines) + 1} > ")
        command = line.strip().strip("\ufeff\u200b").strip()
        if command == "/end":
            logging.info("收到 /end，提交 %d 行", len(lines))
            return "\n".join(lines).strip()
        lines.append(line)
        logging.info("已收到第 %d 行，长度 %d，等待 /end", len(lines), len(line))


def read_prompt() -> str:
    logging.info("等待新问题、/multi 或 /paste")
    prompt = input("你 > ").strip()
    if prompt == "/paste":
        return read_clipboard()
    if prompt == "/multi":
        return read_multiline()
    logging.info("单行输入已收到，长度 %d", len(prompt))
    return prompt


def execute_tool(name: str, arguments: dict, files: list[str]) -> str:
    tool = registry.get(name)
    if tool is None:
        return f"未知工具：{name}"

    is_reader = name == "read_sub_dict_file"
    logging.info("调用 %s 参数 %r", name, arguments if is_reader else list(arguments))
    try:
        result = tool.handler(**arguments)
    except (TypeError, ValueError, AttributeError, OSError) as error:
        logging.warning("工具执行失败：%s", error)
        return f"工具执行失败：{error}"

    if isinstance(result, str):
        return result
    if is_reader:
        logging.info("读取到 %d 个文件：%s", len(result), list(result))
        files.extend(result)
    return json.dumps(result, ensure_ascii=False)


def request_reply(model: str, messages: list[dict], tools: list[dict]) -> dict:
    response = requests.post(
        "http://localhost:11434/api/chat",
        json={"model": model, "messages": messages, "tools": tools, "stream": False},
        timeout=120,
    )
    if not response.ok:
        raise requests.HTTPError(f"（{response.status_code}）{response.text}")
    return response.json()["message"]


def run_turn(model: str, messages: list[dict], tools: list[dict], prompt: str) -> str:
    """只在收到最终回复后将本轮消息写入历史。"""
    logging.info("新问题：%d 行", len(prompt.splitlines()))
    turn = messages + [{"role": "user", "content": prompt}]
    files = []
    for step in range(1, MAX_REQUESTS + 1):
        logging.info("正在发送第 %d 次请求到 Ollama /api/chat", step)
        reply = request_reply(model, turn, tools)
        logging.info("第 %d 次请求成功，本轮已回传的文件：%s", step, files)
        turn.append(reply)
        if not reply.get("tool_calls"):
            messages[:] = turn
            return reply.get("content") or "（模型未返回文本）"

        for call in reply["tool_calls"]:
            function = call["function"]
            name = function["name"]
            result = execute_tool(name, function["arguments"], files)
            turn.append({"role": "tool", "tool_name": name, "content": result})

    raise RuntimeError("Ollama 工具调用达到上限。")


def main():
    parser = argparse.ArgumentParser(description="在终端与本地 Ollama 模型对话")
    parser.add_argument("model", help="本地模型名，可用 ollama list 查看")
    parser.add_argument("--debug", action="store_true", help="显示 Skill 目录、工具调用和返回文件路径")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO if args.debug else logging.WARNING,
                        format="[诊断] %(message)s")

    skill_meta = load_skill_meta()
    system_prompt = build_system_prompt(skill_meta)
    logging.info("系统提示包含 %d 个 Skill 摘要：%s", len(skill_meta), list(skill_meta))

    messages = [
        {"role": "system", "content": system_prompt},
    ]
    tools = [tool.definition(name) for name, tool in registry.items()]
    print("macOS 输入 /paste 直接发送剪贴板文本。/exit 结束对话。")
    print("多行输入用 /multi，末尾单独一行 /end，粘贴时请包含 /end 后的换行。")
    while True:
        try:
            prompt = read_prompt()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if prompt == "/exit":
            break
        if not prompt:
            continue

        try:
            answer = run_turn(args.model, messages, tools, prompt)
            print(f"Ollama > {answer}")
        except requests.RequestException as error:
            print(f"Ollama 请求失败：{error}")
        except RuntimeError as error:
            print(error)


if __name__ == "__main__":
    main()

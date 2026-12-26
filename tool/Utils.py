from fnmatch import fnmatch
from pathlib import Path

from tool.Tool import Tool


def read_sub_dict_file(
    directory: str, file_name_match: str = "*", is_recursion: bool = False,
) -> dict[str, str]:
    """按文件名通配符筛选，返回绝对文件路径到 UTF-8 文本的映射。"""
    root = Path.cwd() / directory
    if not root.is_dir():
        return {}

    paths = root.rglob("*") if is_recursion else root.iterdir()
    return {
        str(path): path.read_text(encoding="utf-8-sig")
        for path in paths
        if fnmatch(path.name, file_name_match) and path.is_file()
    }


read_sub_dict_file_info_dict = {
    "read_sub_dict_file": Tool(
        description="read file content in path, allow wildcard matching, "
                    "allow recurse traversal, return them as dict，"
                    "example:  "
                    "读取当前目录下所有文件 read_sub_dict_file(\"skills\") "
                    "读取指定目录下的 bat 文件，不递归: read_sub_dict_file(\"skills\", \"*.bat\") "
                    "递归读取所有 rs 文件: read_sub_dict_file(\"skills\", \"*.rs\", True) "
                    "支持绝对路径 read_sub_dict_file(\"/tmp/example\", \"*.md\", True)",
        parameters={
            "type": "object",
            "properties": {
                "directory": {
                    "type": "string",
                    "description": "Absolute or relative directory path",
                },
                "file_name_match": {
                    "type": "string",
                    "description": "file name, allow wildcard matching string",
                    "default": "*",
                },
                "is_recursion": {
                    "type": "boolean",
                    "description": "find the file recursing or not",
                    "default": False,
                },
            },
            "required": ["directory"],
        },
        handler=read_sub_dict_file,
    ),
}


def get_str_hash(text: str, hash_algo: str = "sha256") -> str:
    import hashlib
    import sm3utils

    hasher = hashlib.sha256
    if hash_algo == "sha256":
        hasher = hashlib.sha256
    elif hash_algo == "sha512":
        hasher = hashlib.sha512
    elif hash_algo == "sm3":
        hasher = sm3utils.sm3
    hex_digest = hasher(text.encode("utf-8")).hexdigest()
    return hex_digest


get_str_hash_info_dict = {
    "get_str_hash": Tool(
        description="get a string hash",
        parameters={
            "type": "object",
            "properties": {
                "text": {
                    "type": "string",
                    "description": "the string which will be hashed",
                },
                "hash_algo": {
                    "type": "string",
                    "description": "digest algorithm",
                    "enum": ["sha256", "sha512", "sm3"],
                },
            },
            "required": ["text"],
        },
        handler=get_str_hash,
    ),
}

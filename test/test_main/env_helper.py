import os
import tempfile
from typing import Dict, Optional


def _needs_quoting(val: str) -> bool:
    """判断值是否需要用双引号包裹。"""
    if val == "":
        return True
    # 包含空白、#、或引号时需要引用
    return any(ch.isspace() for ch in val) or "#" in val or '"' in val or "'" in val


def _escape_value(val: str) -> str:
    """对值做适当转义并用双引号包裹（如果需要）。"""
    if val is None:
        return ""
    s = str(val)
    if _needs_quoting(s):
        # 转义内部双引号和反斜杠
        s_escaped = s.replace("\\", "\\\\").replace('"', '\\"')
        return f'"{s_escaped}"'
    return s


def _parse_env_file(path: str) -> Dict[str, str]:
    """
    从 .env 文件读取已有的 KEY=VALUE 对（忽略注释和空行）。
    非严格解析：支持 KEY=VALUE 和 KEY="VALUE" 两种形式。
    """
    result = {}
    if not os.path.exists(path):
        return result

    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip()
            # 去除双引号包裹（以及简单的转义）
            if len(val) >= 2 and val[0] == '"' and val[-1] == '"':
                inner = val[1:-1]
                inner = inner.replace('\\"', '"').replace("\\\\", "\\")
                val = inner
            elif len(val) >= 2 and val[0] == "'" and val[-1] == "'":
                val = val[1:-1]
            result[key] = val
    return result


def write_env_file(
    env_path: str,
    kv: Dict[str, Optional[str]],
    *,
    merge: bool = True,
    overwrite: bool = False,
    ensure_dir: bool = True,
) -> str:
    """
    将键值字典写入 .env 文件。

    Args:
        env_path: 目标 .env 文件路径（可以是相对或绝对路径）。
        kv: 要写入的键值对，value 可为 None（写成空字符串）。
        merge: 如果 True（默认），会读取已有文件并合并（新 kv 覆盖旧值）。
        overwrite: 如果 True，则忽略原文件，直接覆盖；若为 True 则 merge 被忽略。
        ensure_dir: 如果父目录不存在，是否创建（默认 True）。

    Returns:
        写入完成后的 env_path（字符串）。
    """
    env_path = os.path.abspath(env_path)
    dirpath = os.path.dirname(env_path)
    if ensure_dir and dirpath and not os.path.exists(dirpath):
        os.makedirs(dirpath, exist_ok=True)

    old = {}
    if not overwrite and merge:
        old = _parse_env_file(env_path)

    # 合并：先放旧的，再覆盖为新的（这样 new kv 覆盖 old）
    merged = dict(old)
    for k, v in kv.items():
        # None -> empty string
        merged[k] = "" if v is None else str(v)

    # 原子写入到临时文件再重命名
    fd, tmp_path = tempfile.mkstemp(prefix=".env.tmp.", dir=dirpath or None, text=True)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            # 按键排序写入，便于对比（也可以保留原来顺序，按需修改）
            for key in sorted(merged.keys()):
                val = merged[key]
                f.write(f"{key}={_escape_value(val)}\n")
        os.replace(tmp_path, env_path)
    finally:
        # 如果临时文件还在（出现异常），尝试删除
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except Exception:
                pass

    return env_path


from contextlib import contextmanager

def _ensure_str_dict(d: Dict) -> Dict[str, str]:
    return {str(k): ("" if v is None else str(v)) for k, v in d.items()}
@contextmanager
def temporary_env(env_vars: Dict[str, object]):
    """
    上下文管理器：临时设置 os.environ 中的变量，退出时恢复原来的值（或删除新设置的）。
    用法：
        with temporary_env({"A": "1", "B": 2}):
            # 在这里 os.environ["A"] == "1", os.environ["B"] == "2"
        # 出上下文后，恢复进入上下文前的环境
    """
    env_vars = _ensure_str_dict(env_vars)

    # 保存原始值（用 None 代表原本不存在）
    original = {}
    for k in env_vars.keys():
        original[k] = os.environ.get(k, None)

    try:
        # 设置新值
        for k, v in env_vars.items():
            os.environ[k] = v
        yield
    finally:
        # 恢复原始值
        for k, old in original.items():
            if old is None:
                # 原本不存在 -> 删除现在的（如果存在）
                if k in os.environ:
                    del os.environ[k]
            else:
                os.environ[k] = old

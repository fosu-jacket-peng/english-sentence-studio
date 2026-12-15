"""通过官方 Codex CLI 的 ChatGPT 登录完成解析，不读取或复制登录凭据。"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

SCHEMA_PATH = Path(__file__).resolve().parent / "analysis_schema.json"
TIMEOUT = 240


class CodexError(Exception):
    pass


def cli_environment():
    env = os.environ.copy()
    # 本路线只使用 ChatGPT 登录，不允许环境中的 API Key 覆盖认证方式。
    for key in list(env):
        if key.upper() in {"OPENAI_API_KEY", "CODEX_API_KEY"}:
            del env[key]
    return env


def process_options():
    options = {"env": cli_environment(), "encoding": "utf-8", "errors": "replace"}
    if os.name == "nt":
        options["creationflags"] = subprocess.CREATE_NO_WINDOW
    return options


def codex_status():
    executable = shutil.which("codex")
    if not executable:
        return {"installed": False, "ready": False, "message": "未找到 Codex CLI。安装后使用 codex login 登录 ChatGPT，再重新启动本程序。"}
    try:
        checked = subprocess.run([executable, "login", "status"], capture_output=True, timeout=15, **process_options())
    except (OSError, subprocess.TimeoutExpired):
        return {"installed": True, "ready": False, "message": "暂时无法检查 Codex 登录状态，请确认 Codex 可正常启动后重试。"}
    # 不向页面暴露原始输出，其中可能含账户信息或诊断内容。
    output = (checked.stdout + "\n" + checked.stderr).lower()
    if checked.returncode == 0 and "logged in using chatgpt" in output:
        return {"installed": True, "ready": True, "message": "已通过 ChatGPT 登录，可使用账户的 Codex 订阅额度。"}
    if checked.returncode == 0 and "api key" in output:
        return {"installed": True, "ready": False, "message": "Codex 当前使用 API Key 登录。请在终端运行 codex login，改用 ChatGPT 登录后重试。"}
    return {"installed": True, "ready": False, "message": "Codex 尚未通过 ChatGPT 登录。请在终端运行 codex login 完成登录，再点击重新检查。"}


def explain_failure(output):
    text = output.lower()
    if any(word in text for word in ("usage limit", "rate limit", "insufficient_quota", "quota exceeded", "limit reached", "429")):
        return "Codex 账户额度暂时不足或请求受限，请等待额度恢复后重试。不会自动切换到付费 API。"
    if any(word in text for word in ("401", "unauthorized", "not logged in", "token expired", "refresh_token")):
        return "Codex 登录已失效，请在终端运行 codex login 重新通过 ChatGPT 登录。"
    if any(word in text for word in ("connection", "network", "dns", "timed out", "stream disconnected", "error sending request")):
        return "Codex 无法连接服务，请检查网络或代理后重试。"
    if "schema" in text:
        return "Codex 未能按要求生成结构化解析，请重试或更新 Codex CLI。"
    return "Codex 未完成解析，请确认 Codex 能正常使用后重试；程序没有切换到 API。"


def run_codex(prompt):
    status = codex_status()
    if not status["ready"]:
        raise CodexError(status["message"])
    executable = shutil.which("codex")
    if not executable:
        raise CodexError("Codex CLI 路径已变化，请重新启动程序。")
    with tempfile.TemporaryDirectory(prefix="yuxi-codex-") as temp_dir:
        output_path = Path(temp_dir) / "analysis.json"
        args = [executable, "--no-daemon", "--ask-for-approval", "never", "exec",
                "--ignore-user-config", "--sandbox", "read-only", "--skip-git-repo-check",
                "--ephemeral", "--color", "never", "--json", "--cd", temp_dir,
                "--output-schema", str(SCHEMA_PATH), "--output-last-message", str(output_path)]
        for feature in ("shell_tool", "unified_exec", "apps", "plugins", "browser_use", "computer_use", "multi_agent", "multi_agent_v2", "image_generation", "goals", "pets"):
            args.extend(["--disable", feature])
        args.append("-")
        try:
            completed = subprocess.run(args, input=prompt, capture_output=True, timeout=TIMEOUT, **process_options())
        except subprocess.TimeoutExpired:
            raise CodexError("Codex 解析等待超时，本次进程已停止。请稍后重试；已提交的请求可能仍会消耗订阅额度。") from None
        except OSError:
            raise CodexError("无法启动 Codex，请检查程序安装状态后重试。") from None
        if completed.returncode:
            raise CodexError(explain_failure(completed.stdout + "\n" + completed.stderr))
        try:
            if output_path.stat().st_size > 2_000_000:
                raise CodexError("Codex 返回的解析过长，请缩短句子后重试。")
            content = output_path.read_text(encoding="utf-8-sig").strip()
        except OSError:
            raise CodexError("Codex 未返回完整解析，请重试。") from None
        if not content:
            raise CodexError("Codex 返回了空解析，请重试。")
        return content

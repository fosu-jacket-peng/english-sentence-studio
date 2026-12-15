# 语析 · Sentence Studio

[![Tests](https://github.com/fosu-jacket-peng/english-sentence-studio/actions/workflows/tests.yml/badge.svg)](https://github.com/fosu-jacket-peng/english-sentence-studio/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

一个面向中文学习者的英文句子语法解析工具。在本地网页中输入英文，自动获取翻译、句子主干、分层结构和关键语法讲解。

默认通过本机官方 Codex CLI 的 **ChatGPT 登录**进行分析，无需在程序中填写 API Key。请求需要联网，并使用所登录账户可用的 Codex 额度；额度不足或调用失败时不会自动切换到付费 API。

## 功能

- 默认提供自然中文翻译；展开详细讲解后补充直译。
- 句型、主干提取，以及主语、谓语、宾语等成分的颜色标记。
- 从句、非谓语结构的递归拆解与修饰关系说明。
- 默认固定四部分的快速解析，按需展开详细讲解。
- 关键语法、搭配、翻译顺序与歧义提示。
- 本机学习记录、搜索、复制和 Markdown 笔记导出。
- 两条可离线查看的人工编写示例。
- 可选 DeepSeek、OpenAI 或其他兼容 API、本机模型接口。
- Codex 服务启动时预热、连续解析复用进程，每句保持独立上下文，并显示分项耗时。

## 启动

需要 Python 3.10 或更高版本。程序只使用 Python 标准库，不需要运行 `pip install`。

先下载本仓库的 ZIP 并解压，或使用 Git：

```powershell
git clone https://github.com/fosu-jacket-peng/english-sentence-studio.git
cd english-sentence-studio
```

会员模式还需要安装[官方 Codex CLI](https://developers.openai.com/codex/cli)，并完成 ChatGPT 登录：

```powershell
codex login
codex login status
```

Windows 用户双击 `start.cmd`；也可以在项目目录运行：

```powershell
python app.py
```

浏览器会自动打开本地页面。默认地址为 `http://127.0.0.1:8765`；端口占用时自动尝试后续端口。使用期间保持启动窗口打开，按 Ctrl+C 退出。

```powershell
# 不自动打开浏览器，或指定起始端口
python app.py --no-browser --port 8765
```

输入句子后，点击「开始解析」或按 Ctrl+Enter。顶部状态栏会显示当前登录与解析方式。详细配置见 [使用说明](使用说明.md)。

## 快速解析与按需展开

默认先生成四部分：**翻译 → 主干 → 结构拆解 → 关键语法（最多两条）**。每个成分只附简短说明，标题、标签和颜色由程序统一排版。

Codex 快速解析显式使用 `low` 推理档位，详细讲解使用 `high`。档位按每次请求设置，不修改本机 Codex 的全局配置。新结果底部会显示服务确认的档位。

需要深入学习时，点击结果下方「展开详细讲解」，补充直译、更细的从句内部分析、主干中文含义及翻译步骤。补充过程中仍可阅读快速结果；失败时保留已生成的内容。

展开成功后保存在同一条学习记录里，可一键返回快速解析。再次展开使用已保存的详细结果，不重复调用模型。也可以在输入区直接选择「详细讲解」。原有历史记录继续可用。

## 常驻服务与等待时间

会员模式会在程序启动时预热一个官方 Codex `app-server`，通过本机进程管道复用连接。每个句子使用独立的临时会话，完成后释放；在终端按 Ctrl+C 退出程序时，会一并结束本程序启动的服务。

服务意外退出后，下次提交会重新建立连接。已经提交的解析不会自动重发，避免重复使用额度。此服务独立于你正在使用的 Codex 桌面端，不会结束其他 Codex 会话。

结果底部显示总耗时、连接准备时间、生成与等待时间，以及是否复用了常驻服务。常驻减少启动和初始化开销；网络和模型生成仍可能需要较长时间，不能保证完整解析在几秒内完成。

## 数据与凭据

解析成功后，原句和结果保存在本机 `.local/history.sqlite3`。本机设置位于 `.local/settings.json`。Git 已忽略整个 `.local` 目录，不会随源码同步学习记录、设置或密钥。

会员模式通过官方 CLI 使用已有登录，不读取、复制或展示登录令牌。Codex 在临时目录中创建只读会话，固定使用官方 OpenAI 提供商，禁用插件、已有 MCP 服务、命令执行和浏览器等无关工具。自定义 OpenAI 接口配置会被拒绝，不会自动转入 API。

若手动选择 API 模式，其计费与 ChatGPT 会员分开。API 密钥默认不写入磁盘；勾选记住密钥后会以明文保存在本机配置文件中，不要分享该文件。

## 测试

```powershell
python -m unittest discover -s tests -v
node --check web/app.js
```

Python 测试使用模拟进程与本机测试接口，不需要真实 Codex 登录或 API Key，不消耗模型额度。JavaScript 语法检查需要 Node.js；运行程序本身不需要 Node.js。

## 文件结构

```text
app.py                 本地 HTTP 服务、结果校验与历史记录
codex_bridge.py        Codex 常驻服务、登录检查与结构化解析
analysis_schema.json   模型输出结构约定
quick_schema.json      快速解析的精简输出结构
web/                   网页界面
tests/                 自动化测试
start.cmd              Windows 启动入口
使用说明.md             完整操作说明
```

AI 语法分析和翻译可能有误，请结合上下文核对。

## 贡献与开源许可

欢迎提交 Issue 或 Pull Request，详见 [贡献指南](CONTRIBUTING.md) 和 [更新记录](CHANGELOG.md)。

本项目采用 [MIT 许可证](LICENSE)。此许可证适用于本项目源码；Codex、ChatGPT 和其他 AI 服务仍遵循各自的服务条款与账户额度规则。

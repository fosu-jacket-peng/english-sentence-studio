# 参与贡献

欢迎通过 Issue 报告问题，或提交 Pull Request 改善语法解释、界面和兼容性。

## 本地开发

使用 Python 3.10 或以上版本克隆并启动项目，无需第三方 Python 依赖：

```powershell
git clone https://github.com/fosu-jacket-peng/english-sentence-studio.git
cd english-sentence-studio
python app.py
```

修改网页文件后刷新浏览器；修改 Python 服务后重启程序。

## 提交前检查

```powershell
python -m unittest discover -s tests -v
node --check web/app.js
```

测试不需要真实账户、密钥或 Codex 额度。新增模型接入逻辑时，请使用模拟接口或模拟进程测试，不在自动化测试中调用真实服务。

提交说明请写清楚解决的问题、行为变化和验证方法。涉及网页展示时，可以附上使用公开示例生成的截图。

## 报告问题

请提供操作系统、Python 版本、复现步骤和界面错误提示。与 Codex 有关时，可以补充 `codex --version` 和是否通过 ChatGPT 登录，不要粘贴原始凭据、完整诊断日志或私人学习资料。

不要提交 `.local/`、`.env`、API Key、Codex 登录令牌或个人学习记录。若问题可能泄露凭据，请优先使用仓库 Security 页提供的私密报告功能；没有该入口时，请勿在公开 Issue 中粘贴敏感内容。

提交的贡献按本项目的 [MIT 许可证](LICENSE) 发布。

# Maya Codex

Maya 2024 内置 Codex 面板。当前版本为 **v0.6.7 预览版**，已在 Windows 上的 Maya 2024 中文版验证。

- 复用 Codex 的 ChatGPT 登录，或接入 OpenAI、Gemini、Claude、DeepSeek 的官方 API。
- 查询和修改场景，支持逐次确认、默认权限和完全访问。
- 撤销本轮中 Maya 支持撤销的操作。
- 在左侧搜索、置顶、重命名和归档本地聊天记录。侧栏记住宽度和展开状态。

## 安装

先启动过一次 Maya 2024。如果需要 Codex 登录，再安装 Windows 版 Codex 或可运行 App Server 的 Codex CLI。面板会查找已安装的 Codex，也可将环境变量 MAYA_CODEX_EXE 指向 codex.exe 的绝对路径。

解压到固定的可写目录，退出 Maya 后双击 **Install Maya Codex.cmd**。安装器会从 Windows 的 Autodesk 注册信息和标准安装位置查找 Maya 2024，也支持非 C 盘安装。找不到时会弹窗，请选择 Maya 2024 的 bin 目录里的 mayapy.exe。若有多个语言配置，会弹出列表供你选择。

如果需要手动安装，可在项目根目录用 PowerShell 运行下列命令。请将路径换成你的 Maya 安装位置。

~~~powershell
& 'C:\Program Files\Autodesk\Maya2024\bin\mayapy.exe' .\setup_panel.py
~~~

安装器会识别唯一的 Maya 2024 用户配置。若有多个语言配置、使用了自定义目录，或无法自动识别，可在 Maya 的 Python 脚本编辑器运行下列命令查询路径。

~~~python
import maya.cmds as cmds
print(cmds.internalVar(userScriptDir=True))
~~~

将返回路径传给安装器。

~~~powershell
& 'C:\Program Files\Autodesk\Maya2024\bin\mayapy.exe' .\setup_panel.py --scripts-dir '你的 Maya 用户脚本目录'
~~~

重启 Maya，从顶部 **Codex AI** 菜单或窗口右边缘的图标打开面板。点击面板的账号图标选择连接。

## 连接服务商

右上角账号菜单提供 Codex 登录和四家官方 API。Codex 的 ChatGPT 登录使用账号适用的额度。OpenAI、Gemini、Claude 和 DeepSeek 的 API 入口分别验证各自的密钥并读取模型列表，API 用量按对应服务商计费。

可从账号菜单粘贴密钥，或在启动 Maya 前设置 OPENAI_API_KEY、GEMINI_API_KEY、ANTHROPIC_API_KEY、DEEPSEEK_API_KEY 中对应的变量。通过菜单输入的密钥只留在当前 Maya 会话内存中。切换服务商会开始新对话，输入框和新回复会标注当前服务商。历史中的旧回复缺少来源记录时显示为「助手」。API 使用的是当前所选服务商，打开历史后继续发送会向当前服务商提供近期聊天文字。

四家 API 复用面板现有的 Maya 工具确认和撤销。请选择支持工具调用的模型。推理等级按模型和连接协议提供。选择「默认」沿用原有请求行为，DeepSeek 的默认连接关闭思考模式。官方 API 的回复按请求结果显示。

## 第三方中转站

点账号菜单中的 **添加自定义 API**，填写显示名称、API 协议、HTTPS 基础地址和中转站发的 Key。常见的 OpenAI 兼容中转站选 **OpenAI Chat Completions**，地址填写中转站提供的基础地址，例如 https://gateway.example/v1。面板自动添加 /chat/completions 等路径。也支持 OpenAI Responses、Anthropic Messages 和 Gemini GenerateContent 协议。

模型 ID 可手动填写，也可留空读取远程模型列表。手动指定模型时，首次发送才验证密钥和模型。中转站需要转发工具调用、工具结果和推理参数，模型才能执行相应功能。OpenAI Chat Completions 兼容连接的「低 / 中 / 高」会发送 reasoning_effort。若接口拒绝档位，可选「默认」，或在中转站支持时选择 OpenAI Responses。请求内容会经过该中转站。

自定义连接支持系统网络设置和直连。地址、显示名、协议、网络选项和模型 ID 保存在本地 gateways.json。API Key 仅保留在当前 Maya 会话内存中。更换地址或协议时使用该连接的新密钥。gateways.json 由 Git 忽略。

### 网关超时

如果出现 HTTP 504 或 524，请先检查场景和「撤销本次」。生成失败前已执行的 Maya 操作可能仍在场景中。可以先测试一句简短对话，再用一条简单建模指令测试工具调用。反复超时时可降低推理等级，或把报错时间和模型名称发给中转站排查。

## 卸载

退出 Maya 后，双击 **Uninstall Maya Codex.cmd**。使用手动安装命令时，可加上 --remove 来卸载。如果安装时指定了 --scripts-dir，卸载时也传入同一路径。卸载会清理保存的 Maya Codex 工作区记录及自启动区块，工作区原文件会备份到 backup 目录。

安装器只改写 userSetup.py 中 Maya Codex 自己的标记区块。安装前已有内容会备份到本地 backup 目录。

## 权限和本地数据

初次安装默认为逐次确认。完全访问会直接以当前用户权限运行 Maya Python，可修改本机文件。保存和导出等文件操作无法通过「撤销本次」恢复。

文字历史保存在项目的 history 目录。权限、推理等级和侧栏布局分别保存在 routine.json、reasoning.json 和 sidebar.json。上述文件和备份均由 Git 忽略。截图会随选中的消息发送，历史文件只记录是否附图。

Codex App Server 的工具隔离接口仍是实验功能，Codex 更新可能影响兼容性。

## 测试

~~~powershell
& 'C:\Program Files\Autodesk\Maya2024\bin\mayapy.exe' -B -m unittest discover -s tests -p 'test_*.py'
~~~

## 许可证

MIT，见 [LICENSE](LICENSE)。

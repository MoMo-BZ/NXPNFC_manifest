## 2.4 开发重点与验收

1. 发现版本。启动检查四个官方来源，手动刷新绕过缓存。按平台、十六进制版本字段、完整标签识别候选。保持固定组合与动态分支独立。
2. 核对配套。新增版本先对照 README、集成指南交付表及实际 refs，再更新 nxpnfc/catalog.json，复核固件和 DTA，导出 XML 并在空目录下载验证。
3. 下载体验。优先验证重复下载、局部失败、补齐和本地修改保护。下一步在虚拟显示环境验收 GUI。打包、许可证和发布独立安排。

### 2026-12-15

- [官方版本表](https://github.com/NXPNFCProject/NFC_NCIHAL_docs/tree/NFC_AR_00_7E800_17.07.00_OpnSrc) 与 Reference 一致。AN13303 第 11–12 页交付表和第 18 页 DTA 说明支持当前组合。固件使用同名发布标签，DTA 固定 br_ar_new_dta_arch 的 6eb33a2。旧 eSE clients 虽有同名标签，未列入 A17 独立交付项。GitHub Releases 返回空，发布时间未知。
- discover --github-releases 全部已知仓库查询成功。A17、A16 分别用 refs --json 比对 13、16 项，标签取解引用提交，分支取查询时 HEAD。实际刷新未发现更高 Android 平台或 A17 新候选。命名规则变化或全新仓库仍需人工核对。
- A17 空目录 download --depth 1 --jobs 5 及独立 verify 均通过 13/13。重复下载跳过 13 项。另建仅含 Reference 的目录后加入 DTA，跳过 1 项并补齐 1 项。
- A16 空目录同参数下载及独立 verify 均通过 16/16，保留 Experimental。python3 -m unittest discover -s tests 共 12 项通过，虚拟显示测试跳过 1 项。Ruff 检查和格式检查通过。
- 未进行桌面 GUI、Android 编译和设备测试。

- GUI 精简为五列，按需展示候选、取消、重试和日志。目录检查区分未下载和真实失败。精简后 14 项测试通过，虚拟显示测试跳过，待实机确认布局。

## 历史验收
### P0 / P1 验收
- 使用隔离目录执行 repo init 和 repo sync -j4，A17 的 13 个 HEAD 与清单一致。
- 将 A17 XML 导入锁文件，使用 --depth 1 --jobs 5 从公开 Git 下载 13 个项目，再按锁文件 verify 全部通过。
- 查询官方文档仓库 tags 和 Releases API，最高 Android 系列为 17.07.00，Releases 列表为空。discover 以 Git tags 为依据，仅生成候选。
- 逐个读取 NFC_NCIHAL_docs 对应 Tag README 和集成指南交付表，未发现独立完整 Release Notes。12、13 保持旧清单范围，并不包含独立固件。
- 14.0F.00 和 15.0C.00 采用指南所列传统 Nfc、base、frameworks、libnfc-nci、eSE clients、Weaver、KeyMint 和同标签固件。Keymaster 有标签但交付表未列，暂不纳入。DTA 固定 master 快照。
- 16.09.00 引入 modules_nfc、frameworks_non_updatable，保留 frameworks、libnfc-nci、eSE clients。DTA 表中分支在上游不存在，按指南 DTA 专节固定 br_ar_new_dta_arch。17.07.00 不再独立下载后三个旧组件。
- 14–16 各 16 项，均已核对公开 refs。DTA 快照不代表官方配套，尚缺设备适配和完整交付验证，保留 Experimental。

### P2 / P3 决策与验收
- 保留 Tkinter/ttk。常见 Python 发行版可直接使用，Linux 可能需另装 Tk。PySide6 的复杂表格和模型能力更强，但需打包 Qt 运行库及插件并复核再分发条款，本次未引入。
- 选用 Git 源码、虚拟环境 pip 或 pipx 安装。已构建 wheel 和 sdist，使用独立环境安装 wheel，在源码目录外执行 nxpnfc list 成功。
- macOS App 需评估签名及公证，Windows EXE 需原生打包及签名验证，Linux 建议按目标系统验证 Tk、glibc。优先提供 Python 包，未生成原生安装包。
- 10 项本地测试通过，覆盖本地 Git、模拟断网重试、进程超时与取消、导入和锁文件。Ruff 静态检查和格式检查通过。远端 discover 查询成功，未出现失败项目。
- 待验收：Linux 虚拟显示测试、真实 GUI 操作、Windows/Linux CI、12–15 全量同步和设备验证。CI 仅手动触发时保存构建产物，未配置对外发布。
- 许可证决策留待维护者确认。可比较 MIT 的简短授权文本与 Apache-2.0 的明确专利条款，需核实贡献者授权及第三方材料范围。

### 可移植性与下载模式

- 默认固定提交。仅配置完整时提供 Follow branches。导入和自定义通过 Advanced 触发，可用 Back to release 恢复。
- 从 Git 索引导出干净副本，用 setuptools 构建源码包及 wheel。检查归档成员和源码包属主字段，未发现构建账号、开发机路径或虚拟环境路径。在新虚拟环境离线安装 wheel，从含空格的外部目录执行 nxpnfc list 成功。
- 单元测试 16 项通过，虚拟显示测试跳过。文件管理器调用使用模拟测试，未操作桌面。

### Advanced 菜单精简

- 每次显示 6 项，固定组合允许修改引用，跟踪模式允许同步。保留浅克隆、独立校验、打开下载目录、提交详情和日志。并发调整、状态查询、XML、锁文件和版本比较由 CLI 提供。
- 单元测试 16 项通过，Ruff 通过。已补充菜单项数量及模式切换的虚拟显示测试，本机未运行该显示测试。

### 2026-12-15 阶段验收

用户确认当前 GUI 验收通过。保留 2.4.0.dev0 版本号，本次更新 GitHub 主分支源码，不包含本地工作环境、下载目录或构建产物。

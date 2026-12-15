# NXP NFC 中间件下载工具

保留原有 Repo 用法。省略 `-m` 仍下载 Android 13，Android 12 使用 `-m 12.0D.xml`。

```sh
repo init -u https://github.com/MoMo-BZ/NXPNFC_manifest.git -m manifests/17.07.00.xml
repo sync -j4
```

## 图形界面快速开始

![macOS 下载界面，已选中 Android 17 的 17.07.00 版本及全部 13 个仓库](docs/images/gui.png)

运行 `python3 -m nxpnfc gui`。默认选择 Android 17、17.07.00 和全部 13 项。在 Browse 中选择独立目录，点 Download。再次下载会校验已有源码、跳过匹配项并补齐缺失项。部分失败可用 Retry Failed 重试仍勾选的失败项。

- 默认使用所选版本的固定提交。14–16 仍为实验配置。勾选 Follow branches 后改为跟踪远端分支， 仅适用于 A17，包含动态固件 master，后续用 Advanced → Sync branches 快进，请另选目录。
- 启动时后台检查 docs、Reference、固件及 DTA。完整查询缓存于 `~/.nxpnfc-refs.json`，6 小时内复用。Refresh 强制查询。Partial 表示部分结果沿用缓存，Incomplete 表示查询不完整。检查时间与发布时间分别展示，无法确认发布时间时显示 unknown。
- 候选列表显示当前平台同号新标签、更高版本和新增平台，无法直接下载。新版本需核对交付表、固件和 DTA 后更新 catalog.json。命令行 discover 扫描全部已知仓库，包含历史标签。
- 点击首列表头全选或取消选择可见仓库。Advanced → Category and commit IDs 展开分类和 SHA，Show log 展开日志。下载后自动校验。如需单独复查，选择 Verify download。
- 默认并发 4。自定义并发、status、XML 和锁文件导入导出、版本比较使用下方 CLI 命令。GUI 默认深度 1，需要历史或上游拒绝按 SHA 抓取时取消 Shallow clone 后重试。

修改引用后，点击 Back to release 恢复内置组合。Advanced → Open download folder 打开当前下载目录。GUI 默认目录是当前用户主目录下的 NXPNFCMW_Repos，手输相对路径以启动目录为准。最近目录仅用于下拉选择。

## Python 下载方式

在本仓库根目录运行，需要 Python 3.9+ 和 Git。图形界面另需 Tkinter。
可在虚拟环境执行 `python3 -m pip install .`，安装后在该环境的任意工作目录用 `nxpnfc` 代替 `python3 -m nxpnfc`。

```sh
python3 -m nxpnfc list
python3 -m nxpnfc gui
python3 -m nxpnfc download --release 17.07.00 --target-dir ./a17
python3 -m nxpnfc verify --release 17.07.00 --target-dir ./a17
python3 -m nxpnfc export --release 17.07.00 --repos NXPNFC_Reference,NXPAndroidDTA > subset.xml
```

支持 12.0D.00、13.09.00 和 17.07.00。默认按清单锁定 SHA，下载完整 Git 历史。
A17 采用 12 个发布标签对应的提交，另加 DTA 专用分支快照 6eb33a2。
范围仅含公开仓库，不含完整 AOSP、私有组件和客户补丁。

- 用 `--repos` 指定逗号分隔的仓库名。GUI 默认全选，单击仓库切换选择。
- 将 download 换为 status 查看本地提交，换为 refs 查询远端分支和标签。
- A17 可加 `--latest` 跟踪分支。首次用 download，以后用 sync，校验用 verify，每次保留相同参数。
- 各版本、固定模式、跟踪模式和 Repo 工作区请分目录存放。
- sync 只快进干净的跟踪分支，固定模式只校验。遇到本地修改、未跟踪文件、忽略文件或分叉会报错。
- 部分失败时保留成功仓库，重跑 download 可补齐缺失项。命令失败返回非零退出码。

## V2.x 开发版

Android 14.0F.00、15.0C.00、16.09.00 为实验配置，DTA 使用分支快照。
请先查看 [验收记录](docs/roadmap.md)。不要在同一个目标目录混用不同版本。

```sh
python3 -m nxpnfc lock --release 17.07.00 > a17.lock.json
python3 -m nxpnfc download --input a17.lock.json --depth 1 --jobs 4 --retries 2 --timeout 600 --target-dir ./pinned
python3 -m nxpnfc verify --input a17.lock.json --target-dir ./pinned --json
python3 -m nxpnfc export --input a17.lock.json > pinned.xml
python3 -m nxpnfc lock --input pinned.xml > restored.lock.json
python3 -m nxpnfc diff a17.lock.json restored.lock.json --json
python3 -m nxpnfc diff 16.09.00 17.07.00 > changes.md
python3 -m nxpnfc discover --github-releases > candidates.json
python3 -m nxpnfc lock --release 17.07.00 --ref refs/heads/br_ar_17_aosp_mainline --set NXPAndroidDTA=refs/heads/br_ar_new_dta_arch > custom.lock.json
```

- CLI 默认完整克隆。浅克隆依赖上游允许按 SHA 抓取。超时单位为秒，按单次网络命令计算。Ctrl+C 取消，已完成仓库保留。重试从仓库粒度开始。
- 普通仓库用 --ref 统一指定完整分支、标签或 40 位 SHA。固件和 DTA 保留默认配置，--set 可多次指定独立引用。自定义分支按提交固定，持续跟踪使用 --latest。
- export 默认输出 SHA，--latest 导出分支。--format tag 或 branch 要求所有选中引用类型一致。混合版本请用 SHA。
- 输入文件仅接受内置仓库、同名路径、指定 GitHub 来源及扁平 XML。未知版本标记 unknown。动态 XML 会实时解析，复现请保存锁文件。diff 比较引用和 SHA，XML 无法完整保留自定义来源信息。
- GUI 单击首列勾选任务，选中行后用 Advanced → Set ref 批量设置。日志速度以 Git 实际输出为准。最近目录记录在用户主目录 .nxpnfc-recent.json。
- discover 在已知项目内扫描标签，可选查询官方文档仓库最近 100 个 GitHub Releases，候选不会自动写入目录。

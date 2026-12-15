# NXP NFC 中间件下载工具

保留原有 Repo 用法。省略 `-m` 仍下载 Android 13，Android 12 使用 `-m 12.0D.xml`。

```sh
repo init -u https://github.com/MoMo-BZ/NXPNFC_manifest.git -m manifests/17.07.00.xml
repo sync -j4
```

## Python 下载方式

在本仓库根目录运行，需要 Python 3.9+ 和 Git。图形界面另需 Tkinter。
可在虚拟环境执行 `python3 -m pip install .`，之后用 `nxpnfc` 代替 `python3 -m nxpnfc`。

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

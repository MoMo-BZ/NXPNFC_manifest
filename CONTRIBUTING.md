# 贡献指南

从功能分支提交小范围改动。新增版本需列出公开指南、Tag、解引用 SHA、特殊仓库依据和未验证范围。
不要附带固件、源码包、个人路径或凭据。修改前后运行以下命令。

```sh
ruff format nxpnfc tests
ruff check nxpnfc tests
python3 -m unittest discover -s tests
python3 -m build
```

新增下载逻辑须覆盖失败退出和本地修改保护。变更固定清单时请同时提交导出的 XML 与差异报告。

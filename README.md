# Build request

在本机安装 Python 3 和 GitHub CLI，执行 `gh auth login`。只在本机运行本工具，不要把配置文件提交到这个仓库。

```sh
python3 submit.py OWNER/REPO workflow.yml BRANCH INPUT_NAME --check < /path/to/config.json
python3 submit.py OWNER/REPO workflow.yml BRANCH INPUT_NAME < /path/to/config.json
```

每次传入新的 JSON 对象。第一条命令只检查 JSON 格式，第二条通过本机 GitHub CLI 直接提交给指定的私有仓库。请核对目标仓库、分支和提交工具的代码。构建、日志和产物由目标仓库管理。

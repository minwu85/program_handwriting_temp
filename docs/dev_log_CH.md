# 开发日志（中文，与英文主日志同步）

英文主日志：[dev_log.md](dev_log.md)。两个文件的版本和条目一一对应。

本日志的规则：编码之前先写计划；测试之后再更新条目；历史记录绝不删除；条目按时间顺序排列，最早的在前。

**当前状态：** 0.0.1（项目搭建）已完成并通过测试：一个可安装、通过 3 个冒烟测试的空项目，暂无功能。下一步：0.1.0 核心渲染器（尚未开始）。整体计划见 [dev_roadmap.md](dev_roadmap.md)。

每个版本的工作流程：检查、写文档、制定计划、实现、测试、更新文档、审查、提交（Conventional Commits 格式，使用用户自己的 git 身份）、推送。

---

## 0.0.1：项目搭建（2026-12-18）

**计划**
- 范围：一个空的但能正常工作的 Python 项目：可以安装、可以运行测试，并且让界面代码不进入 `core/`。暂时没有任何功能。
- 要创建的文件：
  - `pyproject.toml`：包名 `handwriting-sim` 0.0.1，src 目录结构，Python 3.11 及以上，依赖 Pillow，开发依赖 pytest。
  - `src/handwriting_sim/__init__.py`（版本号）、`src/handwriting_sim/core/__init__.py`、`src/handwriting_sim/ui/__init__.py`。
  - `assets/fonts`、`assets/templates`、`assets/presets`（各放一个 `.gitkeep`）。
  - `tests/test_smoke.py`：包可以导入并有版本号；Pillow 能生成页面；`core/` 里没有任何文件引用界面代码。
  - `.gitignore`（已就位）：让 `docs/restriction.md`、虚拟环境、缓存、输出和字体文件不进入 git。
  - `LICENSE`（MIT，本来就是用户的）原样提交。
- 环境：复用现有的 `.venv`（Python 3.13），然后执行 `pip install -e ".[dev]"`。
- 依赖：Pillow、pytest、setuptools，没有别的。
- 预期结果：`pytest` 显示 3 个通过，并且 `git status` 永远不会出现 `docs/restriction.md`。
- Git：先提交并推送计划，再把代码放进单独的提交。

**问题**
- 开始前已知：磁盘上有一份此前的草稿。它已被移到 `_old_draft/`（被 git 忽略，没有删除），不作为依据。代码按上面的流程逐个版本重新构建。

**解决**（2026-12-18 已构建并测试）
- 按计划创建了所有列出的文件，没有多出来的。
- `pip install -e ".[dev]"` 可用。包从新的 `src/` 目录导入，版本号显示为 0.0.1。
- 3 个测试通过：有版本号、Pillow 能生成页面、`core/` 没有引用任何界面代码。
- 新提交使用用户自己的 git 身份（作者和提交者）。计划在写任何代码之前已单独提交并推送。
- 限制：`core/` 的保护测试只检查以 `import` 语句写的引用，抓不到用动态方式引入的界面代码。目前可以接受。

**下一步**
- 0.1.0：核心渲染器（加载字体、自动换行、300 DPI 的 A4 页面、命令行）。它的计划会先写进这里，再写任何代码。

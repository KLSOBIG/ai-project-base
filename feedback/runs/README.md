# 验证记录

`python3 .ai/base/scripts/verify.py --profile full --record` 会在本目录生成可提交的验证摘要。

不是每次本地验证都需要提交记录。以下场景建议保留：

- 发布候选版本；
- 重要数据迁移；
- 安全或性能修复；
- 难以复现的生产问题修复；
- 需要审计证据的变更。

完整原始输出保存在 `.ai/work/verify/`，默认不提交 Git。

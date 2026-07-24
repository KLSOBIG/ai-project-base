# 架构与工程决策

每个重要决策使用独立 Markdown 文件，命名建议：

```text
0001-use-postgresql.md
0002-order-idempotency-strategy.md
```

状态只能使用：`proposed`、`accepted`、`superseded`、`rejected`。

不要为普通实现细节创建 Decision。Decision 不做语义压缩，也不因失效而静默删除。决策失效时将状态改为 `superseded`，并在“被替代于”中链接新决策；重大但被否决的方案可保留为 `rejected`，避免未来重复讨论。

# 戏盒

河埠中学剧团的《最后一封信》在午场彩排中临时更换背景道具。场务要知道哪些相似件实际能摆下、谁核实过尺寸及道具能否跨场借用。戏盒按走位约束和已审核的相似关系推荐布景组合，并由走台负责人逐项确认后锁定演练占用。

```sh
python3 -m app demo
python3 -m unittest -q
python3 -m app seed
docker compose up -d --build --wait
```

Python 3.11.2 标准库、SQLite WAL 和 JSON HTTP。入口 `127.0.0.1:18916`。用 `viewer / viewer-demo` 查阅场景及预览组合，`operator / operator-demo` 录入现场实测和核验，`admin / admin-demo` 签发装台定稿。体积、质量和朝向约束适用于虚构排练计划中的非承重布景件。

依次查看 [午场流程](docs/matinee.md) 和 [替代规则](docs/set-rules.md)。`domain/` 负责业务，`runtime/` 负责标准库服务，`tests/` 可由 unittest 自动发现。代码以 MIT 许可发布。

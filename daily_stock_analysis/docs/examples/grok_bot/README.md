# Grok Bot Skill 示例

> 定位：面向外部 Grok Bot 的最小 REST Skill 接入说明（不新增 API、环境变量或 MCP server）
> 状态：上游继承（历史参考）
> 关联：[文档索引](../../INDEX.md)、[OpenClaw Skill 集成](../../openclaw-skill-integration.md)、[文档编写规范](../../DOCUMENTATION-STANDARD.md)
> 最近修订：2026-12-03

给 2026-08-11 [Grok Bot](https://x.ai/bot) 用的最小 Skill 包。只调用 DSA 已有 REST，不引入新 API、环境变量或 MCP server。

把 [`SKILL.md`](SKILL.md) 拷进 Bot 的 Skills 目录，设置 `DSA_BASE_URL`（例如 `http://127.0.0.1:8000`），并先让 DSA 以 `python main.py --serve-only` 或 Docker 长期运行。

完整边界、DecisionSignal Routine、认证限制见 [openclaw Skill 集成](../../openclaw-skill-integration.md)；Grok Bot 与 openclaw 走同一套 REST 契约，本目录的 `SKILL.md` 即最小接入示例。

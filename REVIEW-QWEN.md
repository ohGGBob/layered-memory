# 分层记忆审查


> **状态更新（2026-12-05 晨间 0.4.1，Asia/Shanghai）**：用户授权后已落地三项语义修复——(1) `correct_summary`/`attest` 检查摘要 permission；(2) 省略 `observed_at` 保留 `observed`；(3) `confirm_memory` 拒绝已过期字段；另过期票在查找时驱逐。下文「严重 §2b / 中等 §3 / §4」等描述的是修复前表征；对应测试已反转为新语义锁。`upstream/` 原件未改。
>
> **状态更新（2026-12-05 0.4.2）**：默认行为不变；可选 `forget(..., erase_text=True)` / CLI `--erase-text`（回应严重 §2「显式擦除选项」）；新增公开 `get_memory`（回应 batch 审查「按 id 定位」）；`run_decay` 可选 project/session 过滤。编号发现**不重排**；历史班次正文保留原表述。
>
> **状态更新（2026-12-05 public-prep 小时）**：公开 CI / examples / docs 对齐；`service.py` 相对 `upstream/` **有意分歧**（不再逐字节相同）。包版本仍 0.4.2。

审查对象：用户交付的 schema v4 实现。基线在 `upstream/layered_memory.py`；现行实现在 `src/layered_memory/service.py`（0.4.1 起有意分歧）。通宵包装阶段曾保持字节一致；晨间小时起语义有选择地收紧。

来源：

1. 本机对 `service.py`（1274 行）与原 9 项测试的逐行审计，并用探测脚本和新增回归测试验证行为。
2. 使用 `QWEN_MODEL=qwen4-max /home/box/.local/bin/qwen-tp`（Token Plan 折扣窗口、无工具调用）做独立复核。第一次调用因外壳把 stdin 重定向到 `/dev/null`，模型没读到源码；已用真实 stdin 重跑。若本节撰写时模型输出尚未返回，完整原文会追加在文末「Qwen4-max 原文」。

行号均指 `src/layered_memory/service.py`。

---

## 严重

### 1. 衰减时钟从摄入时刻起算，远期 `valid_from` 的记忆可能永远不会可见，并可能在生效前被 forget

- **位置**：`_retention_start` 389–390 行只返回 `started`；`consolidate` 把 `started` 写成摄入时间 `at`（530–531 行），而不是 `effective_start`；`_summary_live` 358–366 行要求非永久记忆满足 `at < started + 90*DAY`；`confirm_memory` 在 `include_summary=True` 时还要求 `_summary_live`（675–676 行）；`run_decay` 1120–1273 行不检查 `valid_from`。
- **证据**：`valid_from = started + 100d` 的记忆，在 +89 天仍未生效（`_memory_live` 失败），因此无法确认；到 +100 天时摘要又已超过 90 天存活期，检索为空，确认也返回 `None`。`run_decay(now=started+90d)` 会直接 `external/summary` 再 `_forget`。见 `tests/test_invariants.py` 中 `test_future_valid_from_after_retention_is_never_searchable` 与 `test_decay_forgets_future_valid_memory_at_ninety_days`。
- **影响**：预约在 90 天之后才生效的事实会成为死数据；若有人跑衰减，数据会被逻辑删除并 tombstone 来源。
- **建议**：先保持现状并靠测试锁住。若要修，应让衰减/存活时钟从 `max(started, valid_from or started)` 起算，或禁止确认之外的衰减处理尚未生效的记忆。这是语义变更，需产品确认。

### 2. `_forget` 隐藏并 tombstone 来源 point，但不擦除文本；领养会把别的记忆的来源一并存档

- **位置**：`_forget` 721–750 行对 membership ∪ adopted 的 point 执行 `hidden=1` + 写入 `tombstones`，不改 `question`/`answer`。`forget_memory` 752–760 行只需 `memory:forget` 与作用域匹配。`record_adoption` 786–803 行。
- **证据**：遗忘后 `read_point` 返回 `None`，但库内文本仍在；`source_hash` 不能重放。若 A 领养了 B 的来源 point，忘 A 会隐藏 B 的来源（B 的 membership 和摘要保留）。原测试 `test_forget_a_keeps_b_source_relationship` 记录了后半；新测试 `test_forget_hides_and_tombstones_points_but_leaves_text` 记录了文本残留。
- **影响**：调用方若把 `forget_memory` 当成“删除内容”，会在 SQLite 文件里留下明文。领养使遗忘产生跨记忆的隐藏/tombstone 副作用，可能让另一条记忆失去可再录入的来源键。
- **建议**：文档化为明确不变量。若产品要求 forget 即擦除，应在 `_forget` 中同时清空文本，或提供级联 erase 的显式选项。不要在无测试的情况下悄悄改变领养副作用。
- **0.4.2 落地**：默认仍留文案；可选 `erase_text=True` / `--erase-text`（另需 `conversation:erase`）。领养跨记忆副作用仍在。

---


### 2b. `correct_summary` / `attest` 不检查摘要 permission，知道 id 和 version 即可改写或作证

- **位置**：`correct_summary` 628–639 行只要求 `memory:write` 和 `_memory_live`，不调用 `_allows(access, m["permission"])`。永久摘要额外要 `memory:confirm`，仍然不要摘要锁。`attest` 815–826 行只要 `memory:evidence` + `memory:attest` 与 `_memory_live`。
- **证据**：`test_correct_summary_does_not_require_the_summary_permission`：只有 `memory:write` 的调用方搜不到加了 `permission="memory:confirm"` 的摘要，但仍可以把摘要改成另一段文本。qwen4-max 在独立复核的思考稿里也将此列为权限边界问题。
- **影响**：摘要 permission 只能挡住检索和持票读详情，挡不住篡改和证据操纵。调用方若已从别处拿到 memory id 与 version，就可以改写自己无权阅读的摘要，或通过作证影响能读到它的人的冲突裁决。
- **建议**：这是值得修的权限漏洞，但属于语义收紧。先用测试锁住现状；若要修，应在 `correct_summary`、`attest`（以及同样只看 `_scoped` 的 `forget_memory`）中复用 `_allows`。需要明确：遗忘是否允许“只忘、不准读”。

## 中等

### 3. `correct_summary` 未传 `observed_at` 时会把已有 `observed` 写成 NULL

- **位置**：628–653 行。`observed = None if observed_at is None else stamp(observed_at)`，随后无条件 `SET summary=?, observed=?`。
- **证据**：`test_correct_summary_without_observed_at_clears_existing_observed`。只改措辞就会丢掉观测时间，进而影响无证据时的 `state_time`。
- **影响**：脚误式修正可能让该记忆在冲突组里失去时间优势。
- **建议**：语义修复候选：仅在显式传入 `observed_at` 时更新该列。先有表征测试，改代码需另开变更。

### 4. 已过期字段仍可被确认成 permanent，但既读不到也会被衰减删掉

- **位置**：`confirm_memory` 684–689 行只检查键存在、未 deleted、permission，**不**调用 `_field_live`，因此不看 `expires`。`_field_live` 369–374 行对永久字段仍然执行 `at < expires`。`run_decay` 1148–1153 行删除过期字段时不排除 `permanent=1`。
- **证据**：`test_confirming_an_expired_field_does_not_make_it_readable`：确认返回新 version，行上 `permanent=1`，但 `read_permanent_details` 为 `None`，随后 decay 发出 `expire/field`。
- **影响**：调用方可能以为“确认等于钉住”，实际上显式 `expires` 优先于 permanent。对摘要同样成立：已确认摘要若带 `expires`，衰减仍会清空摘要（`test_explicit_expiry_clears_a_confirmed_summary`）。
- **建议**：至少让 `confirm_memory` 拒绝已经不 live 的字段/摘要，避免写出“permanent 但不可读”的状态。`expires` 压过 permanent 若是设计意图，应在文档中写死。

### 5. 证据只能让「尚未确认摘要」的竞争者覆盖已确认事实

- **位置**：`_search` 1057–1080 行。有 permanent 成员时先按 `(confirmed_seq, state_time, score)` 选确认赢家；能凭更晚 `verified_at` 翻盘的 `newer_verified` **只包含 `not permanent` 的成员**。
- **证据**：与原测试 `test_late_ingest_is_not_a_new_observation` 一致（新事实未确认 + 证据）。若先确认新事实的摘要，之后即使丢掉证据，也会因更大的 `confirmed_seq` 继续获胜（本夜写测试时踩到过）。
- **影响**：这很可能是设计而不是漏洞，但调用方容易误解“有证据就总能赢”。
- **建议**：保持语义，已在 `DESIGN.md` 与证据测试注释中写明。

### 6. `search` / `open_details` / `retrieve_locked` 没有独立的读权限；票是能力凭证

- **位置**：`search` 1111–1118 行不做 `_require`。`open_details` 935–940 行、`retrieve_locked` 942–952 行同样不要求 `memory:read_pinned`。可见性靠 `_scoped` + `_summary_live`（含摘要 permission）。票绑定 `access.location`（907–919 行），不绑定权限集合。
- **证据**：`test_search_does_not_need_a_read_permission`：空权限仍能搜到 `permission is NULL` 的摘要；带摘要锁的记忆不可见。`test_open_details_is_location_bound_and_does_not_need_read_pinned`：去掉 `memory:read_pinned` 仍可持票读字段；换 session/owner 不行。
- **影响**：在“Access 只由服务端构造”的前提下可以接受。若有人把 Access 暴露给半可信调用方，空权限就能读未加锁摘要。票在 5 秒窗口内也是持有即读。
- **建议**：保持现状，文档强调 Access 的信任边界。如需收紧，再增加 `memory:search` / 打开票时复检 `memory:read_pinned`。

### 7. `run_decay` 是 owner 全局的，一次调用会处理该 owner 的全部 project/session

- **位置**：1120–1128 行。权限名已是 `memory:decay_owner`。原测试保证旧名 `memory:decay` 无效。
- **证据**：`test_decay_runs_across_all_projects_of_the_owner`。
- **影响**：对某个项目有衰减权的操作者，会衰减同一 owner 下其它项目的记忆。这与权限名一致，但非常重。
- **建议**：文档化。若要按 project 衰减，需要新 API，不能把现有函数改窄（语义变更）。

### 8. 票据不消费、过期不驱逐，且只存在于进程内存

- **位置**：856–896、907–919 行。签发用 `time.monotonic() + 5`，查找失败时只返回 `None`，不 `pop`。`field_catalog` 还用了 `BEGIN IMMEDIATE` 写事务，尽管票不入库存。
- **证据**：`test_ticket_expires_on_monotonic_clock_not_business_now`：业务时间跳 10 天票仍有效；monotonic +5.01 秒后失效，但 `token in svc._tickets` 仍为真。多实例不共享票。
- **影响**：高并发签发会导致进程内字典缓慢增长。多进程部署时票无法跨进程使用（调用方必须粘在同一实例）。
- **建议**：查阅时驱逐过期票（行为兼容）；文档化进程内限制。不必为此改记忆语义。

---

## 低 / 技术债

### 9. 并发与 SQLite

- 每次调用新建连接，`isolation_level=None`，写事务 `BEGIN IMMEDIATE`，`timeout=10`，未开 WAL（默认 delete journal）。线程安全主要靠 SQLite + 票锁。
- `confirmed_seq` 在写事务内 `MAX(...) + 1` 且列 UNIQUE，多线程确认不会撞号（`test_concurrent_confirms_allocate_unique_confirmed_seq`，25 个并发 `record_point` 也通过）。
- 多进程同时写可以工作，但会串行化；重负载下 10 秒 busy timeout 可能不够。`field_catalog` 无必要地抢写锁。
- **建议**：下一班可考虑 `PRAGMA journal_mode=WAL` 和 `PRAGMA busy_timeout` 可配置，属于存储层改进，不改 API 语义。

### 10. ID 复用：当前实现是安全的

- Point 使用 `AUTOINCREMENT`，删除最大 id 后新 id 仍更大（原测试覆盖）。
- Memory id 为 `uuid4().hex`，遗忘后行保留 `forgotten=1`，id 不回收（新测试覆盖）。
- `source_hash` 含 `len(owner):owner` 前缀，不同 owner 可用同一 `source_key`；tombstone 后禁止重放。
- uuid 主键冲突没有重试，概率可忽略。

### 11. 其它边角

- `search` 先把该 owner 全部未遗忘记忆读进 Python（989–999 行），规模上来后会慢。
- `append_details` 把已删除键也算进 64 上限，复用已删键抛 `ValueError`（其它失败路径多返回 `None`），API 不一致。
- `classify_details` / `append_details` / 字段管理需要 `memory:write` **且** `memory:manage_fields`，与确认、遗忘的权限切分是清楚的。
- 给字段/摘要赋 permission 时必须自己已持有该权限（491–492、447–450 行），不能提权。已测试。
- `attest` 只需 `_memory_live`，不要求 `_summary_live` 或摘要 permission（823–826 行）：可对你看不见摘要的记忆作证，证词会影响能看见它的人的检索排序。信任边界仍是 Access。
- `valid_to` 是闭区间（`at <= valid_to`），`expires` 是开区间（`at < expires`），边界不一致，容易踩。
- 默认短时窗口参数名叫 `short_seconds` / `points_per_second`，实际只决定检索返回多少最近 point，并不限制写入速率。
- `TemporaryDirectory` 在 `service.py` 中未使用。

---

## 建议补充的回归测试（本夜已落地的打勾）

- [x] 缺权：confirm / forget / attest（双权限）/ field_catalog / 赋权升级；无摘要权限仍可 `correct_summary`（当前行为）
- [x] search 无读权限时的可见性与短时窗口
- [x] 票的 location 绑定、monotonic 过期、确认后作废、不能用票读永久字段
- [x] 并发 `record_point` 与 `confirm_memory`
- [x] forget 后文本残留 + tombstone
- [x] 衰减阶段 30/45/60/75/90 的动作序列
- [x] `valid_from` 远期不可见且会被 90 天衰减 forget
- [x] 过期字段可被 confirm 但不可读；确认摘要仍受 `expires` 约束
- [x] 证据在改字段、确认字段后仍有效，`correct_summary` 后失效
- [x] `correct_summary` 清空 `observed`
- [x] decay 跨 project；跨 owner 隔离；约束 session > user
- [x] 已删字段键不可复用；不兼容数据库文件被拒绝
- [ ] 仍可补：票在权限被收窄后（字段 permission 不再持有）是否立即失效（代码会经 `_field_rows` 拒绝，值得加一条）；多进程不共享票；WAL/busy 压测；`attest` 对无摘要权限记忆是否成功

---

## 不应改动的既有语义（避免误修）

1. 字段维护、字段过期、确认只加 `version`（确认还加 `revision`），**不加** `summary_revision`，不得作废摘要证据。
2. 旧权限名 `memory:decay` 不能当成 `memory:decay_owner`。
3. Point AUTOINCREMENT 永不复用；tombstone 的 source 不能重放。
4. 忘 A 不得删除 B 的 membership 或 B 的摘要，即使 A 领养了 B 的 point（隐藏/tombstone 可以发生）。
5. 不同 scope 的相同 `canonical_key` / `fact_key` 不得合并。
6. 纠正旧约束措辞，不得让它赢过已确认的更新约束。
7. 晚摄入但观测更早的事实，不能只靠摄入顺序覆盖已确认事实。
8. v3→v4 迁移后 `summary_revision` 必须等于迁移前的 `revision`。
9. 只确认字段、不确认摘要时，90 天后摘要不可检索，但永久字段仍可读；只要还有未删除的永久字段，90 天衰减不得直接 forget 该记忆。

---

## Qwen4-max 原文与对照

以下为 2026-12-05 约 00:18–00:19（Asia/Shanghai）`qwen-tp` + `qwen4-max` 在无工具、stdin 粘贴源码模式下产出的**正式中文审查报告**（会话 `55eb6c42-57b8-4352-a3e7-e243da3454da`）。行号按粘贴文本估算，可能有小幅偏移。该次运行未执行测试。

本文件上方的编号发现（1–11、2b）**保持不变**。正式报告里与它们重合的点不再重编号；仅在本节后列出本夜审计尚未单列、但报告证据充分的补充项（若有）。

### 正式报告全文

<details>
<summary>展开 Qwen4-max 独立审查原文（2026-12-05）</summary>

# Qwen4-max 独立审查

说明：以下行号按你粘贴的 `layered_memory.py` 文本逐行估算，可能有 ±2 行偏移；定位以函数名为准。全部结论基于静态阅读，未运行任何测试（按你的要求未调用工具）。

先给总判断：权限模型的主干（`_allows` / `_scoped` / `_require`）是对的，`summary_revision` 与 `revision`/`version` 的分离、AUTOINCREMENT、tombstone 防重放、票据的 version/permission 复核都成立。真正的问题集中在三处：**保留期锚点用 `started` 而非生效时间**、**`correct_summary`/`attest` 绕过了摘要 permission 门**、**forget/decay 的跨上下文副作用**。另有一处粘贴层面的语法问题需要先排除。

---

## 严重

### S1. `valid_from` 在未来时，保留期从 `started` 起算，记忆会在生效前/刚生效就被衰减销毁
- 位置：`layered_memory.py:351-353`（`_retention_start` 返回 `m["started"]`），`363-377`（`_summary_live`/`_field_live` 用同一锚点），`1167-1272`（`run_decay` 各 stage），`508-520`（consolidate 去重也按 `started + 90d` 过滤）。
- 证据：`consolidate` 里 `effective_start = max(at, start)`（497 行）只用于校验 expires/valid_to 和 details 过期，**不写入 `started`**；`started` 恒等于入库时刻 `at`（531 行）。`_retention_start` 无条件返回 `started`。
- 触发条件：`Draft(valid_from=t+80*DAY)`。`t+75d` 时 stage 75 删光全部非 permanent 字段（此时记忆尚未生效）；`t+90d` 时 stage 90 置空 summary，若没有 permanent 字段则触发 `_forget`（1254-1272 行）——记忆在生效后 10 天内被整体遗忘。
- 影响：预约/未来生效类记忆被静默销毁，属数据丢失；且 `_field_live` 的 75 天 cutoff 会让字段在 `valid_from` 之前就对读取不可见。
- 测试覆盖：无。9 个测试全部用 `valid_from=None`。
- 建议：先写回归测试（未来 `valid_from` + 推进 `run_decay`，断言字段/摘要仍在），再决定把锚点改为 `max(started, valid_from or started)`。若 DESIGN 明确"保留期从入库起算"，则至少要在 `consolidate` 拒绝 `valid_from > started + 75d` 的草稿，避免创建即注定被毁的记忆，并文档化。

### S2. `correct_summary` 不检查摘要 `permission`，可覆写自己无权读取的 gated 摘要
- 位置：`layered_memory.py:627-652`，关键是 636-644 行只走 `_memory_live`（355-361 行，不含 `_allows`），而非 `_summary_live`。
- 证据：`_memory_live` 只查 scope/forgotten/时间窗；`m["permanent"]` 时才追加 `memory:confirm`。对**非 permanent 且 `permission="secret"`** 的记忆，持有 `memory:write` 但不含 `"secret"` 的 access 可直接改写 summary。
- 触发条件：access 有 `memory:write`、无目标 permission；目标记忆非 permanent、带 permission 门。
- 影响：permission 模型的完整性被绕过——不能读却能毁掉/篡改受保护内容。附带一个信息泄露旁路：639-640 行 `if m["summary"] == summary: return version` 在 permanent/permission 检查**之前**执行，构成等值预言机，可逐次猜测 gated 摘要内容（对 permanent 记忆同样有效）。
- 测试覆盖：无。
- 建议：先写测试（无 permission 的 access 调 `correct_summary` 应 `PermissionError`/`None`；等值重试不应泄露命中与否的差异），再在写入路径补 `_allows(access, m["permission"])`，并把等值短路移到权限检查之后。

---

## 中等

### M1. `attest` 同样绕过 permission 门，且可在摘要已失效/为空时注入证据，影响 canonical 竞争
- 位置：`layered_memory.py:804-832`，824 行用 `_memory_live`；`_search` 的 `newer_verified` 分支 `1067-1079`。
- 证据：attest 只要求 `memory:evidence`+`memory:attest`，不要求 `memory:write`，也不查 `_allows`/summary 是否存活。`search` 本身无任何权限要求（1110-1117 行），可拿到 version。
- 触发条件：仅持 evidence/attest 权限的主体，对 gated 或已衰减（summary=NULL）的记忆 attest，`observed_at=now`。
- 影响：在 canonical 分组里，一条被 attest 的非 permanent 记忆可凭 `verified_at` 压过 permanent 记忆（1067-1079 行），即"只有证据权限"的主体能改变检索胜出者；对 NULL 摘要写入的证据则是孤儿数据。
- 测试覆盖：无（`test_late_ingest...` 只覆盖正常路径）。
- 建议：先写测试，再决定 attest 是否应要求 `_summary_live` 或至少 `_allows`。若"证据可先于摘要生效"是设计，需文档化并限制其对竞争的影响。

### M2. `correct_summary` 传 `observed_at=None` 会把既有 `observed` 重置为 NULL
- 位置：`layered_memory.py:645-651`，`SET summary = ?, observed = ?` 无条件写入。
- 证据：`observed = None if observed_at is None else stamp(...)`（632 行），UPDATE 不保留旧值。
- 触发条件：对已有 `observed` 的记忆改措辞时不传 `observed_at`。
- 影响：`state_time`（1048-1053 行）退回 `-inf`，canonical 竞争与"晚到入库不算新观测"的语义被破坏；与 `test_late_ingest` 想保护的语义相冲突。
- 测试覆盖：无。
- 建议：先写测试（改措辞不传 observed，断言 `observed` 保持），再改为 `observed = COALESCE(?, observed)` 或仅在显式传参时更新。

### M3. `run_decay` 是 owner 全量、跨 project/scope，且无视 permission 门
- 位置：`layered_memory.py:1125-1128`（`WHERE owner = ?`，无 scope/project 过滤），整个 stage 逻辑不查 `_allows`。
- 证据：在 project A 的上下文持 `memory:decay_owner`，会衰减/遗忘该 owner 在 project B、其它 session 的记忆，并删除自己无 permission 的字段。
- 影响：权限名 `decay_owner` 暗示这是 owner 级维护（`test_legacy_decay_permission...` 也只验证权限名），但破坏性操作跨上下文生效；若该权限按项目授予，则构成跨项目数据破坏。
- 测试覆盖：仅覆盖权限名，未覆盖跨 project 行为。
- 建议：若属设计，补一条"跨 project 衰减是预期"的测试并文档化；若不是，按 `access.location`/scope 过滤。先写测试固定当前语义再改。

### M4. forget/erase 的跨上下文副作用：隐藏并 tombstone 他人/他会话的 point，破坏存活记忆的幂等重试
- 位置：`layered_memory.py:720-749`（`_forget`），`751-759`（`forget_memory` 仅 `_scoped`），`393-404`（tombstone 阻断重放）。
- 证据：user/project scope 记忆的 membership 可来自多个 session/project（consolidate 只要求 point 属于 access.location，memory 可以是 user scope）。`_forget` 对全部 affected point 一律 `hidden=1` + tombstone。
- 触发条件：从 session s1 forget 一条 user-scope 记忆，其 membership/adopted 含 s2、project B 的 point。
- 影响：(a) 其它会话的 point 被隐藏、source_key 永久不可重放；(b) 存活记忆 B 的源 point 被隐藏后，B 的 `consolidate` 幂等重试会因 `_point` 失败而返回 `rejected`（470-471 行），客户端误判 B 失败；(c) `read_point` 对 B 的源返回 None。
- 测试覆盖：`test_forget_a_keeps_b_source_relationship` 覆盖**同会话** adopted 情形，并把隐藏+tombstone 断言为预期；跨会话/跨 project 与"重试被拒"未覆盖。
- 建议：同会话副作用属既有语义（见末节），不要改。但应补跨会话测试，并评估 forget 是否应只隐藏"独占证据"point；至少文档化"B 的幂等重试在 A 被遗忘后会 rejected"。

### M5. forget 只隐藏、不擦除 point 文本；erase 也不触及派生 summary
- 位置：`layered_memory.py:733`（仅 `hidden=1`），`761-783`（erase 只清 point 的 question/answer）。
- 证据：`_forget` 不调用 erase 逻辑，question/answer 原文留在 points 表；`erase_point_text` 不处理由该 point 派生的 `memories.summary`。
- 影响：声称"遗忘"后原文仍在库中（直连 DB 可读）；擦除 point 后摘要可能仍含同样的敏感内容。属隐私/合规缺口而非越权。
- 测试覆盖：无对文本残留的断言。
- 建议：文档化"forget=隐藏+防重放，彻底擦除需 erase_point_text；summary 是独立留存对象"。若要求真删除，先写测试再在 `_forget` 内联擦除。

### M6. permanent 与 expires 的优先级：expires 可把 permanent 记忆推向自动遗忘
- 位置：`layered_memory.py:1131-1145`（expire 分支不查 permanent），`1254-1272`（stage 90 末尾的自动 `_forget` 不查 permanent）。
- 证据：`_summary_live`（368 行）中 expires 对 permanent 同样生效；`run_decay` 到期置空 summary 后，若没有存活的 permanent 字段，`_forget` 会把 `permanent` 重置 0、`confirmed_seq` 置 NULL。
- 触发条件：`confirm_memory` 后再设/已设 `expires`，到期且无 permanent 字段。
- 影响：已确认记忆被整体遗忘。"expires 优先于 permanent"在检索侧是一致的，但"自动 forget 也作用于 permanent"是否是设计需要明确。
- 测试覆盖：`test_permanent_field_after_summary_decay` 只覆盖无 expires 的 permanent 字段存活。
- 建议：先写测试固定预期（permanent+expires 到期后应保留还是遗忘），再决定是否在自动 forget 前加 `permanent` 保护。

### M7. 票据进程内存储 + 永不失效清理 + 可重复消费
- 位置：`layered_memory.py:276-277`（`self._tickets` 实例字典），`879-888`（只增不删），`906-918`（`_ticket_for` 不删除 token）。
- 证据：多实例部署时 `field_catalog` 与 `open_details` 落在不同进程则 token 无效；过期 ticket 永不清理；TTL 内可无限次 `open_details`。
- 影响：(a) 多实例/负载均衡下功能失效；(b) 反复调 `field_catalog` 造成无界内存增长（DoS 面）；(c) 若预期"一次性票据"，当前不满足。
- 测试覆盖：无（现有测试只验证 confirm 后失效与非法 token）。
- 建议：先写测试（过期、重复消费、跨 location 拒绝），再决定：票据落库或加过期清扫；一次性语义若需要则在 `_ticket_for` 命中后 pop。多实例限制至少文档化。

### M8. `search` / `open_details` / `retrieve_locked` 无基础权限要求
- 位置：`layered_memory.py:1110-1117`、`934-939`、`941-951`。
- 证据：三者均无 `_require`。空 `permissions` 的 Access（dataclass 允许 `frozenset()`）只要 location 匹配即可读取所有 `permission=None` 的摘要；持 token 即可读字段。
- 影响：模块自身不强制"记忆可读"这一基础权限，完全依赖上游构造 Access 时的把关（`Access` docstring 已声明只由可信服务端构造）。若上游漏配，等于无门槛读取。
- 测试覆盖：无。
- 建议：这是信任边界设计，可保持现状，但应补一条"空权限 access 仍能 search"的测试把语义钉死，并在文档中明确上游责任；`open_details` 的字段 permission 复核（926 行）已到位，无需改。

---

## 低 / 技术债

### L1. 粘贴文本中 `@dataclass` 前有多余前导空格（疑似粘贴伪影）
- 位置：`layered_memory.py:177, 202, 212, 227, 236, 246, 253`（` @dataclass(frozen=True)`）。
- 证据：装饰器行以空格开头，若文件中确实如此会 `IndentationError`，无法 import。
- 影响：若为真实内容则整个模块不可用；但项目存在 `__pycache__`，更可能是粘贴伪影。
- 建议：不改代码，先确认真实文件；若属实则属阻断级而非低。

### L2. 未使用的导入
- 位置：`layered_memory.py:12` `from tempfile import TemporaryDirectory`。
- 建议：可清理，纯技术债。

### L3. 无 WAL，读写互相阻塞
- 位置：`layered_memory.py:306-319`（`_transaction`，未设 `journal_mode`）。
- 证据：默认 rollback journal；写用 `BEGIN IMMEDIATE`（正确，避免升级死锁），但读事务与写事务互斥，`timeout=10` 后抛 `database is locked`。
- 影响：多进程读多写少场景吞吐受限。`confirmed_seq` 的 `MAX+1`（692-701 行）在写事务内计算，靠 SQLite 锁保证跨进程唯一，这点是对的。
- 建议：可评估开 WAL；先补并发测试再动。

### L4. `_search` 全量加载 owner 记忆 + 约束分组 O(N²)
- 位置：`layered_memory.py:988-998`（`fetchall()` 无 scope 过滤），`1095`（`next(row for row in rows ...)`）。
- 影响：记忆量大时每次检索线性扫描、约束查找平方级。
- 建议：性能债，先有基准再优化。

### L5. `field_catalog` 用写事务但只读 DB
- 位置：`layered_memory.py:869`（`_transaction(write=True)`）。
- 证据：票据写在内存，DB 侧无写入，却拿 `BEGIN IMMEDIATE` 写锁。
- 影响：不必要的写串行化。
- 建议：可改读事务；注意保持"票据在事务成功后才可见"的现有行为。

### L6. 票据 deadline 用真实 `time.monotonic()`，`now` 参数无法模拟过期
- 位置：`layered_memory.py:887, 913, 921`。
- 影响：5 秒过期路径只能靠 sleep 测，现有测试无法覆盖。
- 建议：注入时钟以便测试；属可测性债。

### L7. 字段保留期按记忆年龄而非字段创建时间
- 位置：`layered_memory.py:372-377`、`578-597`（append 允许到 75 天）、`1176-1236`。
- 证据：fields 无 created 列；第 44 天 append 的字段会在第 45 天 stage 被删。
- 影响：晚到字段寿命极短。
- 建议：若属设计则文档化；否则需要字段级时间戳，改动较大，先写测试固定预期。

### L8. tombstones / forgotten 行无界增长
- 位置：`layered_memory.py:107-110`、`739-749`。
- 影响：长期运行库体积增长；forgotten 行保留 scope_ref/started 等元数据。
- 建议：文档化保留策略，必要时加清理任务。

---

## 建议补充的回归测试

按优先级：
1. **未来 `valid_from` + `run_decay`**：断言生效前字段不被删、生效后摘要不被提前销毁（对应 S1）。
2. **gated 摘要的 `correct_summary`/`attest`**：无 permission 的 access 应被拒；等值重试不泄露命中差异（S2/M1）。
3. **`correct_summary` 不传 `observed_at`**：断言 `observed` 保持（M2）。
4. **字段管理 API 全链路**：注意 `setUp` 的 access **不含 `memory:manage_fields`**，所以 `append_details`/`correct_detail`/`classify_details` 目前完全没被测过；补权限门、容量/保留键冲突、permanent 字段改值需 confirm 等分支。
5. **跨会话/跨 project forget**：user-scope 记忆遗忘后，其它会话 point 的可见性、source_key 重放、存活记忆 consolidate 重试被 rejected（M4）。
6. **permanent + expires**：到期后是否自动 forget（M6）。
7. **票据**：5 秒过期、TTL 内重复消费、跨 location 拒绝、权限撤销后 open 复核、多实例 token 不互通（M7）。
8. **run_decay 30/45/60/75 各 stage** 的顺序、幂等、多次运行；现有只覆盖 90。
9. **`correct_summary` 改措辞后旧 attestation 失效**（`summary_revision` 递增使 `verified_at` 失配）——目前只有字段过期不作废证据的正向测试，缺措辞变更作废证据的反向测试。
10. **`record_point` 幂等与跨 location source_key 冲突**、`erase_point_text` 后存活记忆 summary 仍可见。
11. **空权限 access 的 search 行为**（钉死 M8 语义）。
12. **不兼容 DB 拒绝初始化**、v3→v4 之外的迁移边界。

---

## 不应改动的既有语义（避免误修）

- **forget A 会隐藏并 tombstone 被 A adopted 的 point_b，即使 B 仍存活**：`test_forget_a_keeps_b_source_relationship` 明确断言 `read_point(point_b) is None`、重放抛 `ValueError`、而 B 的 membership 保留。这是"证据随记忆遗忘"的隐私语义，不要为了让 B 的源可见而回退。
- **tombstone 永久阻断 source_key 重放**：同上测试断言 `ValueError`，属预期。
- **points 用 AUTOINCREMENT、删除后 id 不复用**：`test_deleted_highest_point_id_is_not_reused` 固化，勿改成普通 rowid。
- **`summary_revision` 只在摘要措辞变更时递增**；confirm、字段增改、衰减都只动 `version`/`revision`，**不得**顺手 bump `summary_revision`，否则作废证据（`test_field_expiry_does_not_invalidate_summary_evidence`、`test_late_ingest...` 依赖）。
- **衰减权限名是 `memory:decay_owner`，不是 `memory:decay`**：`test_legacy_decay_permission...` 固化。
- **user/project/session 同名 fact_key 不合并**：`test_same_fact_key_in_distinct_scopes...` 固化。
- **修正旧 constraint 的措辞不改变 `confirmed_seq`、不使其胜出**：`test_correcting_old_constraint...` 固化；`correct_summary` 不应 bump `confirmed_seq`。
- **v3→v4 迁移把 `summary_revision` 初始化为 `revision`**：迁移测试固化。
- **`expires` 在检索侧优先于 `permanent`**（`_summary_live` 368 行）：permanent 只豁免 90 天年龄衰减，不豁免显式 TTL；这一优先级本身一致，不要改成 permanent 绕过 expires（M6 的争议点只在"自动 forget 是否也作用于 permanent"）。
- **非法票据时 `retrieve_locked` 仍返回 constraints**：`test_correcting_old_constraint...` 固化。
- **`confirmed_seq` 用 `MAX+1`，forget 置 NULL 后数值可能复用**：由于新确认恒为当前最大值 +1，对**存活**记忆的排序仍单调，UNIQUE 约束兜底，跨进程由写事务串行化保证。看似风险实则安全，不必改成全局单调计数器（可文档化）。
- **confirm 通过 bump version 使旧票据失效**：`test_permanent_field_after_summary_decay` 固化，勿改为不 bump。

---

补充一句口径：以上均为静态审查结论，未执行测试；`test_layered_memory.py` 的 9 个用例我只做了覆盖比对，没有运行验证。S1/S2 建议在动代码前先用回归测试复现，以免把设计语义误判成 bug。


</details>

### 与本文件编号发现的对照（不覆盖）

| 报告条目 | 本文件已有编号 | 说明 |
| --- | --- | --- |
| S1 valid_from / started 锚点 | 严重 §1 | 一致；本夜已有表征测试 |
| S2 correct_summary 绕过 permission | 严重 §2b | 一致；已有 `test_correct_summary_does_not_require_the_summary_permission` |
| forget/adopt 副作用、文本残留 | 严重 §2 | 一致 |
| 过期字段仍可 confirm | 中等 §4 | 一致 |
| correct_summary 清空 observed | 中等 §3 | 一致 |
| 票不驱逐 / 进程内 | 中等 §8 | 一致 |
| decay 跨 project、search 无读权限 | 中等 §6–7 | 一致 |
| 无 WAL / busy timeout | 低 §9 | 一致；第二班在 DESIGN/README 记为推荐 opener，**不**改 service.py |

### 正式报告中值得记下、但本文件原先未单独成条的补充

1. **`attest` 同样不检查摘要 permission**（报告与 §2b 一并讨论）：只要 `_memory_live` 且持有 evidence+attest，即可对无权阅读的摘要挂证据并影响冲突裁决。本夜已在 §2b 覆盖；CLI 已暴露 `attest`，调用方须知。
2. **`field_catalog` 以 limit=0 检索**：命中列表为空，只带回 constraints 与短时 point——属现有锁定读取流程，不是回归失败。
3. **粘贴层面的前导空格**：报告提到粘贴文本里 `@dataclass` 前可能有空格；仓库内真实文件可导入、测试通过，属粘贴伪影，忽略。


## CLI 快速审查原文（qwen4-max，2026-12-05 ~00:21 Asia/Shanghai）

第二班对新增 CLI 的短审查（stdin 粘贴 `cli.py` + `test_cli.py`，无工具）。不改动上方记忆语义编号发现。

<details>
<summary>展开 CLI 快速审查原文</summary>

# CLI 快速审查（qwen4-max）

> 说明：本报告为静态审查（仅基于所提供的 `cli.py` 与 `test_cli.py` 文本），未运行任何测试；涉及 service 层行为的判断以代码与测试断言为依据。

## 结论

**通过，可合入。** 六个新命令（catalog / open-details / read-fields / attest / adopt / erase-point）全部就位，风格与原有 record/search 一致：统一走 `_service`/`_access`/`_print`，JSON 输出、`set_defaults(func=...)`、退出码约定（成功 0、业务失败 1、`ValueError/PermissionError` 2）均保持一致。`read-fields` 的进程内「先发票后兑现」设计正确，docstring 也解释了原因。测试确实锁住了关键行为（见下）。

关于第 3 点：`test_catalog_open_details_attest_adopt_and_erase` 中，catalog 拿到 token 后，用**新的 `main()` 调用**（即新建 `MemoryService` 实例）执行 `open-details`，断言 `expect=1` 且 `values is None`；随后 `read-fields` 断言 `{"note": "alpha"}` 成功——两条路径都被锁住。严格说这是「跨 service 实例」而非真正的子进程测试，但票据既然存于实例内存，二者等价；若想更硬核可改用 `subprocess.run` 起真实进程。

## 问题

1. **`--now`（及 `--db/--owner/--session/--perm`）只挂在主 parser 上，必须写在子命令之前**。`layered-memory --db x ... search q --now 100` 会报 argparse 错误。测试里 `run_cli` 始终把 `--now` 放前缀所以没暴露，但这是真实用户最容易踩的坑，且 help 文本未提示。
2. **`open-details` 在一次性 CLI 里永远失败**（票据进程内存），命令本身保留没问题，但 help 只写「Read non-permanent field values with a catalog ticket」，未警告 token 不可跨进程使用，用户会误以为是 bug。
3. **`--perm` 是「全量替换」语义**：只要给一个 `--perm`，DEFAULT_PERMS 全部失效。help 有暗示但不够醒目；且未知权限字符串被静默接受（`frozenset(perms)` 不校验拼写），拼错时只会得到下游「X is required」的间接报错。
4. **`record --field` 缺 `=` 时报错不友好**：`item.split("=", 1)` 解包失败抛出的 `ValueError` 消息是 "not enough values to unpack..."，虽被 `main` 捕获返回 2，但用户看不出是哪个 `--field` 格式错了。
5. 小瑕疵：`cmd_catalog` 失败分支输出键序 `{"search", "token"}` 与成功分支 `{"token", "search"}` 不一致（纯外观）；`search` 用位置参数 `query` 而 `catalog/read-fields` 用 `--query`，风格轻微不统一（可接受，因后两者 `memory_id` 已占位置参数）。

## 建议

- 用 `parents=[common_parser]` 或给每个子命令补挂 `--now`（子命令值覆盖全局值），彻底消除问题 1；至少在 `--now` help 中注明「须置于子命令之前」。
- `open-details` 的 help 加一句「ticket 为进程内存票据，跨进程请使用 read-fields」。
- `--perm` 对未知权限值直接报错（对照 DEFAULT_PERMS 全集校验），并在 `--field` 解析处给出 `f"invalid --field {item!r}, expected key=value"` 之类的明确消息。
- 缺失能力（一句话）：还缺只读审计类命令——列出字段键与 pending_details、查看证据/tombstone 状态，便于操作者在 confirm/erase 前核对。

</details>


## CLI 第三班审查原文（qwen4-max，2026-12-05 ~00:24 Asia/Shanghai）

针对 `session` / `classify` / `append` / `audit` 的短审查。已按建议做了**不改 service 语义**的加固：audit 标明 owner 级 raw、`raw_owner_audit` 字段、URI 转义、sqlite 异常捕获、参数前置校验。编号记忆语义发现仍不覆盖。

<details>
<summary>展开 CLI 第三班审查原文</summary>

# CLI 第三班审查（qwen4-max）

## 结论
**基本通过，附条件。** 以下均为对提供摘录的静态审查，未运行任何测试。

1. **session 同进程兑票：成立。** `cmd_session` 只构造一次 `svc`（L492），`catalog`（L534–542）与 `open`（L552）复用同一 `MemoryService`，进程内票据映射得以兑现；`last_token` 兜底（L549）和 `read-fields`（L562–571）进一步降低误用。`SystemExit` 被捕获（L657–660），argparse 报错不会杀死 REPL。票据 TTL 与 `--now` 的交互无法从摘录验证（`--now` 全会话冻结，若 TTL 按业务时钟计算则永不过期，需确认是否符合预期）。
2. **audit 不会误写：成立。** `mode=ro` URI（L289）由 SQLite 强制只读，且全部语句为 SELECT，`finally: db.close()`（L467–468）无泄漏；session 内 audit 另开 ro 连接（L654），不污染写服务。**但只读≠权限正确**，见问题 ①。
3. **classify/append 参数基本够用**：`--version` 强制乐观并发、`--field` 必填可重复、help 明确标注 `memory:manage_fields`（L800、L809），外层 `--perm` 的"覆盖默认全集"语义也有说明（L680–682）。

## 问题
- **① audit 绕过权限模型（最重要）**：`_audit_memory`/`_audit_point` 只校验 `owner`（L298、L390），完全忽略 `access.perms`、scope/session/project。`--perm` 传空也能读到同 owner 跨项目/会话的全部原始行，含 `forgotten` 记忆、`deleted` 字段值、`hidden` 点的 question/answer 原文（L426–427）。`location_match`（L392–399）只是标记而非拦截。若这是有意的"运维审计"定位，必须在 help 中明示；否则是与 forget/erase 语义冲突的泄露面。
- **② URI 拼接未转义**（L289）：路径含 `?` 或 `#` 时 URI 被截断/误解析，可能打开错误文件或报错（不会变可写，但属正确性 bug）。应使用 `path.as_uri()` 或百分号转义。另注意 WAL 库在目录不可写时 ro 连接可能失败。
- **③ session 只捕获 `ValueError/PermissionError/SystemExit`**（L657）：`sqlite3.Error`（锁库、磁盘错误）会直接崩掉整个 REPL；顶层 `main`（L838）同样不接 sqlite 异常，audit 查询期出错也是裸 traceback。
- **④ 小问题**：audit 两 ID 均缺时在查询之后才 `raise ValueError`（L463–464），应先校验；`classify/append` 失败仅输出 `{"version": null}` 无原因区分（版本过期 vs 无权限）；session `search` 只取 `rest[0]`（L525），多词查询必须引号包裹但 help 未提示；`_parse_field` 与 append 是否支持 depth/permission/expires 未在摘录中，无法核实。

## 建议
1. audit 要么按 `access` 过滤 scope/perm，要么在子命令 help 与输出中显式声明"owner 级原始审计，绕过权限"，并考虑加 `--raw` 门槛。
2. `_audit_connect` 改用转义后的 URI；`cmd_session` 与 `main` 增加 `sqlite3.Error` 捕获，REPL 内打印错误后继续。
3. audit 参数校验前置；classify/append 失败时向 stderr 输出原因分类；SESSION_HELP 补各命令所需权限。

**剩余缺口一句话**：写路径与票据闭环已成立，但 audit 是一条绕过 perm/scope 的 owner 级旁路读通道，加上 URI 转义与 sqlite 异常两处健壮性欠账，需补权限声明/过滤和错误兜底后方可放行。

</details>


## correct-* CLI 审查原文（qwen4-max，2026-12-05 ~00:27 Asia/Shanghai）

第四班对 `correct-detail` / `correct-summary` 的短审查。随后在 CLI JSON 中增加了 `observed_at_omitted` / `warning` 字段（不改 service 语义），以便操作者察觉静默清空。

<details>
<summary>展开 correct-* CLI 审查原文</summary>

# correct-* CLI 审查（qwen4-max）

## 结论
**通过（基于 stdin 静态审查，未运行测试）。** CLI 如实透传了两个 API 脚枪，未代为修补语义：`cmd_correct_summary` 不做摘要 permission 检查，`observed_at` 默认 `None` 直传服务层（省略即清空 observed），与 docstring 声明"not softened by the CLI"一致。`correct-detail` 同样只透传权限语义，无额外拦截。

## 问题
1. **help 警告基本到位但有盲区**：子命令列表 help（L928-929）用 "FOOTGUNS" 明示两条脚枪，`--observed-at` 参数 help（L939）也写明清空行为——这两处合格。但：
   - L642-643 的单命令专属 help 用 `add_help=False` 自建，stdin 未给出其内容，**无法确认脚枪警告在 `correct-summary -h` 中复现**；若未复现，用户最常用的求助路径反而看不到警告。
   - L533-534 的 usage 概览无任何脚枪提示。
   - "permanent 需 memory:confirm"、"constraints 拒绝 --observed-at" 仅在 docstring（L288-292），未进入用户可见 help。
2. **清空是静默的**：省略 `--observed-at` 时无 stderr 提示或输出字段（如 `"observed_cleared": true`）标明发生了清空，事后可审计性弱。这不改语义，属可选增强。

## 建议
- 核实并保证单命令 help（L643 分支）复现两条 FOOTGUNS 文案；在 `--observed-at` help 中补充"无法保留旧值，需显式重传原时间戳"。
- 剩余缺口一句话：**脚枪警告依赖用户主动看列表级 help，单命令 help 与运行时均无兜底提示，静默清空 observed 仍可能被无感知触发。**

</details>


## batch import/export 审查原文（qwen4-max，2026-12-05 ~00:30 Asia/Shanghai）

随后已修：permanent 读用 catalog 返回的 version；JSON 解析错误纳入逐行结果；文档化 export 可见性限制。未改 `service.py`（当时）。**0.4.2 起** export 经 `get_memory` 按 id 取 live 摘要。

<details>
<summary>展开 batch 审查原文</summary>

# batch import/export 审查（qwen4-max）

## 结论
**基本合规（静态审查，未运行测试）**：import 全部走 `MemoryService` 公开方法；export 的 raw-audit 仅 `SELECT id`（owner/forgotten/started 只用于过滤排序），未偷读字段值，字段/摘要均经 `search` / `field_catalog`+`open_details` / `read_permanent_details`。但 export 可见性判定和 import 解析错误路径有实质缺陷。

## 问题
1. **export 假阴性（中）**：`export_memory` 依赖 `search(query or memory_id, limit=50)` 及空查询 top-50 兜底；按 id 检索未必命中摘要文本，超出 50 条即误报 `not_visible_via_public_api`。`--all-owner` 发现的 id 反而最容易触发。
2. **版本错配（中）**：`read_permanent_details(..., version, ...)` 用的是 `hit.version`，而非 `permanent_field_catalog` 返回的 `_ver`；两者不一致时读取可能失败或读错版本。
3. **JSON 解析错误逃逸结构化路径（中）**：`iter_jsonl` 的 `ValueError` 在 `for` 迭代处抛出，落在 `import_jsonl` 的 try/except 之外——坏行直接中断整批、丢弃已积累 results，且 `stop_on_error=False` 对解析错误无效，与 op 错误的逐行记录行为不一致。
4. **异常覆盖不全 / 部分写入（低）**：仅捕获 `ValueError/PermissionError/KeyError/TypeError`，其他异常（如 sqlite3.Error）会中断并丢失结果；`record` 中 `record_point` 成功而 `consolidate` 失败时留下半点位且 ctx 已污染（`last_point_id`），`stop_on_error=False` 时后续占位符可能引用不一致状态。
5. **小问题**：非 permanent 字段也被 `memory:read_pinned` 客户端门槛一刀切（偏保守，非泄露）；`list_owner_memory_ids` 硬编码表结构，依赖 documented 边界稳定。

## 建议
- export 改为按 id 的公开定位 API（或服务端提供 get-by-id），去掉 top-50 猜测；permanent 读取统一用 catalog 返回的版本。
- 把 JSON 解析纳入逐行错误记录（在 `import_jsonl` 内解析或让 `iter_jsonl` yield 错误行），保证 `stop_on_error` 语义一致；`record` 失败时回滚/不写入 ctx 别名，并在错误行标注部分写入。

**剩余缺口一句话**：export 的 id→可见性映射靠 top-50 搜索近似且 permanent 版本可能错配，尚不能保证 `--all-owner` 导出的完整性与正确性。

</details>


## 第六班短审（session 测试 / REVIEW-INDEX，2026-12-05 ~00:37 Asia/Shanghai）

可选 `QWEN_MODEL=qwen4-max /home/box/.local/bin/qwen-tp` 审查本班新增的 `tests/test_session.py` 与 `REVIEW-INDEX.md`：**两次非交互调用均超时无正文**（仅 Node 24 内存警告）。不阻塞验收；本地已用 mock `input` 将 `cli.py` 覆盖率提到 ~99%。提示词备份：`notes/qwen6-short.txt`。编号记忆语义发现仍不覆盖、不重排。

## 第七班（batch 可见性 / 错误分支，2026-12-05 ~00:45 Asia/Shanghai）

- 表征并文档化：`--all-owner` 只经 raw-audit 发现 id；无匹配 `--query` 且无永久字段时导出行为 `not_visible_via_public_api`（现含 `hint`）。**当时**不新增 get-by-id、不改 service 语义。**（0.4.2 已补 `get_memory`；summary-live 即可导出。）**
- `batch.py` 解析路径抽成 `_parse_jsonl_line`，`iter_jsonl` / `import_jsonl` 共用规则；覆盖率 ~98%。
- Cloud 状态更正见 `REVIEW-INDEX.md`（曾重写后已恢复原件 SHA-256 `9be6b577…`）。编号记忆语义发现仍不覆盖、不重排。
- 可选 qwen4-max：见 NIGHTLOG（不阻塞）。


## 第八班（batch 100% / service 校验表征，2026-12-05 ~00:48 Asia/Shanghai）

- `batch.py`：去掉与最终 raise 重复的 early unsupported 门闸（错误文案不变）；empty-query export fallback 用 stubbed `search` 诚实覆盖。**batch 覆盖率 100%。**
- 新增 `tests/test_service_validation.py` 表征公开 API 校验/幂等路径；`python -m layered_memory --help` 冒烟。
- 编号记忆语义发现仍不覆盖、不重排；`service.py` 未改。


## 第九班（service 残留分支表征，2026-12-05 ~00:50 Asia/Shanghai）

- 新增 `tests/test_service_branches.py`：OverflowError、project scope+`project=None`、consolidate reject/link、classify/confirm/correct/adopt/attest/open_details 到期字段等公开 API 表征。
- `service.py` 覆盖率 ~99%；**1214** decay stage-60 `break` 在单线程下不可达（见 `coverage-report/NOTES.md`），未改 service。
- 早间无 venv 快照：`/workspace/layered-memory-morning-snapshot`。编号发现不重排。


## 第十班（并发 decay 表征，2026-12-05 ~00:52 Asia/Shanghai）

- `tests/test_concurrent_decay.py`：双/多句柄 `run_decay` 竞赛无异常、`retention_jobs` 无重复；(memory,stage) 完整；decay+writer 点 id 唯一；**owner-global decay** 脚枪用测试锁定。
- 未改 `service.py`；1214 仍文档化为单线程不可达。编号发现不重排。


## 第十一班（示例脚本实测 + seeded stress，2026-12-05 ~00:53 Asia/Shanghai）

- 实测 `operator_walkthrough` / `batch_roundtrip` / `correct_summary_footgun` 全部通过；walkthrough 改用 mktemp JSON；新增 `examples/run_all.sh`。
- `tests/test_stress_seeded.py`：固定种子多线程 writer/search/decay。未改 service；编号发现不重排。qwen 本班跳过。


## 第十二班（一致性复核，2026-12-05 ~00:54 Asia/Shanghai）

- Live tree 与 morning snapshot 关键文件一致；`service.py` ≡ upstream；ACCEPTANCE 计数 110 无漂移。
- 新增 `scripts/check_morning.sh`；修正 `ci.sh` 中 `CI OK` 与 `RUN_EXAMPLES` 顺序。未改 service；编号发现不重排。


## 第十三班（公开 API 对照复审，2026-12-05 ~00:55 Asia/Shanghai）

独立重读 `MemoryService` 公开方法，对照 `tests/`、`DESIGN.md`、`PERMISSIONS.md`、既有编号发现。

### 新表征（不改 service，不重排旧编号）

1. **检索 L1 剥离摘要原文**：`_search` 将 `score < 0.50` 标为 L1，并把 `Hit.summary` 设为 `None`（仍返回 memory_id/version/score）。DESIGN 原先未写清 L1/L2/L3 阈值；已补 DESIGN 小节 + `tests/test_search_levels.py`。
2. **`append_details` 75 天硬门**：`now >= started + 75d` → `None`，同时摘要在 90d 前仍可被 search 命中。REVIEW 低优先级 L7 曾提及字段 75d；现用测试锁定与 search 窗口的错位。

### 已核对、无新增脚枪的 API 面

`record_point` / `read_point` / `consolidate`（含 linked+pending_details 不落库）/ `classify_details` / `append_details` / `correct_detail` / `correct_summary` / `confirm_memory` / `forget_memory`（0.4.2 可选 `erase_text`）/ `erase_point_text`（含 forget 后可 erase）/ `record_adoption` / `attest` / `field_catalog` / `open_details` / `retrieve_locked` / `permanent_field_catalog` / `read_permanent_details` / `search` / `get_memory`（0.4.2）/ `run_decay`（0.4.2 可选 project/session 过滤）。

既有严重/中等项（valid_from、forget 留文本、correct_summary permission/observed、过期字段 confirm、票进程内、decay owner 全局、search 无读权限等）仍成立，本班不重开语义修复。


## 第十四班（操作者材料对齐 L1 / append@75d，2026-12-05 ~00:56 Asia/Shanghai）

- CLI `search`/`append` help 与 session 提示、PERMISSIONS、README、walkthrough 注释对齐第十三班表征。
- CLI 测试锁定：L1 命中 JSON 中 `summary` 可为 `null`；`append` 在 +75d 退出码 1 且 `version: null`。未改 service；编号发现不重排。

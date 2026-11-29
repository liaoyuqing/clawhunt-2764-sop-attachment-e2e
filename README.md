# SOP 待办逐步执行与必填附件拦截 · 端到端用例（Playwright + pytest）

订单 #2764（S4-E2E-013）的交付物：一套可在 CI 里反复跑的端到端用例，把「必填附件拦得住」「下载回来的文件字节没变」「非负责人动手就返回 403」「七步走完实例才是 completed 且每步都有完成人和时间」四件事同时证死。

用例跑在**同仓的契约桩**上，不是预设返回值：桩用 FastAPI + SQLAlchemy 2 实现 S3-SOP（实例 / 步骤 / 附件 / 时间线）与 S2-IAM（会员登录态）的最小契约，数据落在真实数据库行里，每个断言都来自真实的 HTTP 调用与真实的文件字节。换到线上服务时，只改夹具里的服务基址与造数入口，用例正文不动。

Playwright 与 pytest 是同一批用例，不是两套割裂的测试：`python -m pytest tests/e2e -q` 一条命令就会同时跑页面层（`playwright.sync_api` 启动 Chromium、`set_input_files` 传真图、`expect(btn).to_be_disabled()`、整页截图）与接口层（`httpx` 直调完成接口验证服务端裁决），退出码即结论；本机实测 `9 passed`、退出码 `0`。`tests/e2e/sop_task_stepwise.spec.ts` 是同一批断言的 TypeScript 版本（5 个），供已经用 Playwright Test 做 CI 的团队复用，两套共用同一份夹具常量与同一份服务端规则。

所有数据均为虚构：会员姓名以「示例」开头，令牌、机构号、门店号都在运行时随机生成；仓库内不含任何客户名称、真实个人信息或密钥。

## 目录

| 路径 | 内容 |
| --- | --- |
| `tests/e2e/sop_task_stepwise.spec.ts` | Playwright（TypeScript）主用例：5 个用例覆盖 AC1–AC4 的页面层与接口层 |
| `tests/e2e/test_sop_task_stepwise.py` | pytest 用例（9 个）：其中 3 个用 Playwright 驱动 Chromium 打开工作台点按钮/传文件/读时间线，6 个用 httpx 打同一套接口；一条 `pytest` 命令同时跑页面层与接口层 |
| `tests/e2e/fixtures/sop_fixture.py` | 造 7 步实例与两名会员经理（mem_a 负责 / mem_b 旁观），并固化图片 sha256 常量 |
| `tests/e2e/helpers/upload.ts` | `setInputFiles` 封装与 `sha256File()` / `sha256Bytes()` 工具 |
| `tests/e2e/api_client.py` | 直调完成接口的 httpx 会话，绕开页面才测得到服务端裁决 |
| `tests/fixtures/gift-package-200k.jpg` | 199.79 KiB 的合法 JPEG（900×700，204584 字节），sha256 已写进测试常量 |
| `scripts/gen_fixture.py` | 用固定参数重绘那张图并校验摘要（Pillow 13.0.0，quality 95，4:4:4，900×700） |
| `evidence/step3-blocked.png` | 第 3 步未上传附件时「完成本步」置灰 |
| `evidence/step5-text.png` | 第 5 步填写足量文字后按钮可用 |
| `evidence/timeline-completed.png` | 七步全绿、实例 completed、企业时间线八条事件 |
| `reports/e2e-report.html` / `reports/junit.xml` | pytest 的 HTML 报告与 JUnit 报告 |
| `reports/playwright-results.json` | Playwright 原始结果（HTML 报告由 `scripts/run_playwright.py` 现跑现生成到 `reports/playwright-html/`，属构建产物不入库） |
| `docs/checks/` | 运行日志、状态表、反向对照日志、实测数字 |
| `mock_sop_iam/` | S3-SOP / S2-IAM 契约桩（FastAPI + SQLAlchemy 2，含工作台页面） |

## 依赖与运行环境

- Python 3.11+；`pip install -r requirements.txt`
- Node 18+ 与 Playwright：`npm install`，首次需要 `npx playwright install chromium`
- 无需 Docker 即可跑测试；`docker-compose.yml` 提供两个桩容器（s2-iam / s3-sop），供想用容器方式起服务的人使用
- 数据库可换：默认一次性 SQLite 临时库，零外部依赖；把 `SOP_TEST_DATABASE_URL` 指向 PostgreSQL 16 即可让同一批断言跑在真实库上（本机已在 PostgreSQL 16.4 上跑过 9/9，日志 `docs/checks/postgresql-run.log`，JUnit `reports/junit-postgresql.xml`）

环境变量（仅从环境变量读取，代码里没有写死的地址或口令）：

| 变量 | 默认 | 说明 |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./.data/sop_iam.db` | 桩的数据库；测试会改写成一次性临时库 |
| `MOCK_ALLOW_SEED` | 未设置 | 置为 `1` 才开放测试造数接口 `POST /api/dev/seed`（Playwright 需要） |
| `PW_BASE_URL` | 若未设则用环回主机:8000 | Playwright 指向的桩地址；`scripts/run_playwright.py` 会自动挑空闲端口并注入 |
| `PORT` | `8000` | `python -m mock_sop_iam` 起的端口 |
| `SOP_TEST_DATABASE_URL` | 未设置 | 设成 PostgreSQL 连接串时，pytest 改在真实库上建表跑同一批断言 |

## 三条命令跑起来

    pip install -r requirements.txt
    python -m playwright install chromium
    python scripts/run_checks.py

- 第一条装 Python 依赖，第二条装浏览器。
- 第三条一次性生成全部证据：跑 9 个 pytest 用例，写出 `docs/checks/pytest.log`、`reports/junit.xml`、`reports/e2e-report.html`，并刷新 `docs/checks/assertions.json`。期望末行 `9 passed`，退出码 `0`。

另跑 TypeScript 套件（自起桩、自动挑端口、跑 5 个用例、写 `reports/playwright-html/`）：

    python scripts/run_playwright.py

想手工起桩看页面：

    set MOCK_ALLOW_SEED=1
    python -m mock_sop_iam

然后用浏览器打开桩地址下的 `/sop/tasks/{实例号}?token={会员令牌}`。令牌与实例号来自造数接口 `POST /api/dev/seed` 的返回。

容器方式（两个服务共用一份 SQLite 卷，令牌互通）：

    docker compose up --build

本机没有容器运行时（既无 docker 守护进程，也无 WSL 发行版），因此上面这条 compose 命令**未在本机实测**；仓库里的 `docker-compose.yml` 与 `Dockerfile` 只是给有 Docker 的机器准备的等价入口。本文档列出的所有实测数字，都是用等价的「两条独立进程」方式得到的：`scripts/run_playwright.py` 自己拉起一个 `python -m mock_sop_iam` 进程，pytest 的 `base_url` 夹具在会话内另起一个，两者各自持有一次性 SQLite 库，走的仍是同一份 ASGI 应用与同一套 HTTP 契约。

## 与 S3-SOP / S2-IAM 的对接点

本单依赖 S3-SOP 与 S2-IAM，二者尚未交付，所以仓内是同契约的桩。接真实服务时：

1. 把 `tests/conftest.py` 的 `base_url` 夹具与 `scripts/run_playwright.py` 的服务基址指向真实服务；
2. 把 `tests/e2e/fixtures/sop_fixture.py` 的 `build_sop_instance()` 改成调用真实 S3-SOP 建实例、真实 S2-IAM 发两名会员的登录态（返回结构保持 `org_id/site_id/instance_id/mem_a/mem_b`）；
3. 用例正文与断言（状态码、`code`、sha256、步骤数、时间线事件数）不变。

桩实现的接口：

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| POST | `/api/dev/seed` | 造一套虚构租户：两名会员 + 一个 7 步实例（仅 `MOCK_ALLOW_SEED=1` 时开放） |
| GET | `/api/me` | 当前登录会员 |
| GET | `/api/sop/instances/{id}` | 实例全量（含 7 步、每步附件、完成人与完成时间） |
| POST | `/api/sop/instances/{id}/steps/{seq}/attachments` | 上传附件（只收 image/jpeg，原样存字节，不转码） |
| GET | `/api/sop/instances/{id}/steps/{seq}/attachments` | 某步的附件列表（带 sha256 / size） |
| GET | `/api/files/{file_id}/download` | 原样下载附件字节 |
| POST | `/api/sop/instances/{id}/steps/{seq}/complete` | 完成某步（服务端裁决必填项与负责人） |
| GET | `/api/timeline?instance_id=` | 企业时间线事件 |

服务端裁决的三条硬规则都落在 `mock_sop_iam/service.py`：`_require_assignee()` 先判负责人（AC3，403 `FORBIDDEN_NOT_ASSIGNEE`），`complete_step()` 再判必填附件（AC1，422 `STEP_ATTACHMENT_REQUIRED`）与必填文字（422 `STEP_TEXT_REQUIRED`），最后在第七步完成后同一事务里把实例置 `completed` 并写 `completed_at`（AC4）。`upload_attachment()` 原样保存上传字节（AC2），下载即上传。

## 四条验收的落点与证据

### AC1 缺少必填附件时按钮置灰或接口返回 422

- 页面层（`ac1_ui_disabled_without_attachment` / pytest `test_ac1_ui_button_disabled_without_attachment`）：第 3 步未选文件时 `complete-btn-3` 为 `toBeDisabled()` 且 `aria-disabled="true"`，`upload-list-3` 子节点数为 0；通过 `setInputFiles` 上传真实 JPEG 后按钮变可用、附件列表为 1。截图 `evidence/step3-blocked.png`。
- 接口层（`ac1_api_422_without_attachment` / pytest `test_ac1_api_422_without_attachment`）：`POST .../steps/3/complete` 返回 `422`，`body.code == STEP_ATTACHMENT_REQUIRED`，detail 含「必填附件」，且该步仍 pending、无附件留痕。
- 文字必填（pytest `test_step5_requires_text`）：第 5 步不足 10 字返回 `422` `STEP_TEXT_REQUIRED`；页面输入足量文字后按钮可用。截图 `evidence/step5-text.png`。
- 实测：`ac1_api_status=422`、`ac1_ui_btn_disabled=true`、`ac1_ui_upload_count=0`、`ac1_uploaded_btn_enabled=true`。

### AC2 附件下载后的 SHA256 与上传文件一致

- 用例 `ac2_attachment_sha256_roundtrip` / pytest `test_ac2_attachment_sha256_roundtrip`：上传 `tests/fixtures/gift-package-200k.jpg`（`mime=image/jpeg`），取 `file_id` 后下载，逐字节比对。
- 反向护栏（同一用例内）：伪造的 26 字节文本冒充 `image/jpeg` 被文件头检查拒绝（`422 ATTACHMENT_MAGIC`）；真图改名 `.txt` 被扩展名检查拒绝（`422 ATTACHMENT_EXT`）；正常下载响应自报 `image/jpeg` 并带 `X-Content-Type-Options: nosniff` 与 `Content-Disposition: attachment`，浏览器不会嗅探存下的字节。
- 实测：fixture 与下载两侧 sha256 都是 `0a4121624797134dfb8683903c1f0ffcf81cd422f2f3fffe542b187836e226b1`（64 位小写十六进制全等）；下载长度减 fixture 长度 `= 0`；两侧均 204584 字节（199.79 KiB）。日志 `reports/attachment-hash.log`。

### AC3 非负责人调用完成接口返回 403

- 用例 `ac3_non_assignee_forbidden` / pytest `test_ac3_non_assignee_forbidden`：mem_b 持合法令牌但非负责人，`complete` 返回 `403` 且 `body.code == FORBIDDEN_NOT_ASSIGNEE`；随后该步 `completed_at` 仍为 null、`completed_by` 不变、实例仍 `in_progress`；再用 mem_a 调同一接口返回 `200`，证明拦的是人不是接口。响应原文 `reports/403-response.json`。
- 实测：`ac3_status=403`、`ac3_code=FORBIDDEN_NOT_ASSIGNEE`、`ac3_completed_at_null=true`、`ac3_instance_status_after=in_progress`、`ac3_assignee_status=200`。

### AC4 实例状态为 completed，7 步均有完成人与完成时间

- 用例 `ac4_instance_completed_with_audit` / pytest `test_ac4_full_walkthrough_completes`：先上传第 3 步附件，再顺序完成 7 步；最后 `GET` 实例，断言 `status=completed`、`steps.length=7`、每步 `completed_by` 与 `completed_at` 非空且可被 `Date.parse` / `datetime.fromisoformat` 解析；`GET /api/timeline` 有 7 条 `sop_step_completed` 且时间单调不减。`completed_at` 一律由服务端 `datetime.now(timezone.utc)` 落库，返回串以 `+00:00` 结尾。截图 `evidence/timeline-completed.png`。
- 实测：`ac4_status=completed`、`ac4_steps=7`、`ac4_all_have_actor_time=true`、`ac4_timeline_count=7`、`ac4_timeline_monotonic=true`。

机器可读的状态表在 `docs/checks/ac-states.log`（固定字段：AC、状态项、期望值、实测值、证据文件）；直接取值的 `docs/checks/assertions.json` 由 pytest 在会话结束时写出。

## 反向对照（证明检查会变红）

`scripts/run_negative_controls.py` 会为每条 AC 各复制一份仓库、只删掉对应的一处逻辑，再跑匹配用例，结果写入 `docs/checks/negative-controls.log`：

| AC | 删掉的逻辑 | 结果 |
| --- | --- | --- |
| AC1 | 必填附件判断 `if attached is None:` | 用例变红：`assert 200 == 422` |
| AC2 | 原样存字节，改为 Pillow 重存 `quality=80` | 用例变红：`assert 93091 == 204584` |
| AC2 | 文件头与文件尾字节校验 | 用例变红：`assert 201 == 422`（伪造字节被当图收下） |
| AC3 | 负责人判断 `_require_assignee(...)` | 用例变红：`assert 200 == 403` |
| AC4 | 第七步后置 `instance.status = "completed"` | 用例变红：`assert 'in_progress' == 'completed'` |

五处都按预期变红（退出码 1），说明这些断言确实在起拦截作用，而不是空转。

## 最近一次真实运行

- pytest：`9 passed`，EXIT=0，`reports/junit.xml` 记 `tests=9 failures=0`（2026-11-29）。日志 `docs/checks/pytest.log`。
- Playwright（TypeScript）：`5 passed`，EXIT=0。日志 `docs/checks/playwright.log`，原始结果 `reports/playwright-results.json`；HTML 报告在运行 `python scripts/run_playwright.py` 后生成于 `reports/playwright-html/index.html`。
- 三张截图均在 `evidence/`，尺寸 1440 宽整页。

## 已知边界

- 桩默认 SQLite 落地，未用 PG 专有类型；把 `SOP_TEST_DATABASE_URL` 指向 PostgreSQL 16，同一批 9 个用例已在 16.4 上跑通（`docs/checks/postgresql-run.log`）。
- 时间线由服务端在完成事务里同步写入，因此用例跑完即可读到 7 条；真实服务若改成异步补写，可在 `api_client.py` 增加轮询，断言本身不变。
- 附件走原样字节存取；生产若接入对象存储，保持 sha256 与字节不变即可。

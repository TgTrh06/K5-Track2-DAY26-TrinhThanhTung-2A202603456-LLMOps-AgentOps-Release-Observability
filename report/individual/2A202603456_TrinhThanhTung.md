# Báo cáo cá nhân · Day26 Release gate — TrinhThanhTung-2A202603456

> Mọi nhận định đều dẫn bằng chứng từ report JSON, audit log, PR GitHub và trace Langfuse của MSSV `2A202603456`.

## 1. Thông tin

- Họ tên: Trịnh Thanh Tùng
- MSSV (trùng `student.yaml`): `2A202603456`
- Email: *(điền email của bạn nếu cần)*
- Link repository: https://github.com/TgTrh06/K5-Track2-DAY26-TrinhThanhTung-2A202603456-LLMOps-AgentOps-Release-Observability
- Dataset version (in ra khi chạy `eval`): `ds-c7c59ee0be` (cao điểm: `ds-e792da6525`)
- Hệ điều hành / Python: Windows / Python 3.12.6

## 2. CP1 — Trace agent ADK

- Trace Example 1 (span tool), Example 2 (tên/tag/metadata), Example 3 (span từng agent), Example 4 (score):
  - Example 4 (`adk-request`, score `user-feedback = 1`, `NUMERIC`, `"The answer was helpful."`): `trace_id = 7719a0acc153382c46e130cd3fec4de8`.
  - *(Chụp ảnh 4 trace trên Langfuse vào `submission/evidence/` hoặc dán link public trace tại đây).*
- Vì sao Example 2 phải dùng `run_async()`:
  - `propagate_attributes(...)` gắn tên trace, tags và metadata vào **OpenTelemetry context** hiện tại. Trong hàm `async def`, `runner.run()` chạy đồng bộ theo event loop riêng/không giữ đúng async OTel context đang active của khối `with propagate_attributes(...)`, nên các span con của ADK không nhận được các thuộc tính đó. Dùng `await` / `async for` với `runner.run_async()` giữ nguyên OTel context xuyên suốt quá trình chạy agent để các span con kế thừa đầy đủ `trace_name`, `tags` và `metadata`.

## 3. CP2 — Release unit và baseline

- Digest của v1: `sha256:417e8368e80dc27a`
- Trường nào nằm trong digest, trường nào không, vì sao:
  - **Nằm trong digest (`PINNED_FIELDS`):** `model`, `params`, `prompt`, `tools` — vì đây là các trường quyết định trực tiếp hành vi và đầu ra của trợ lý AI.
  - **Không nằm trong digest:** `name`, `description`, `commit_message` — vì đây là metadata mô tả cho con người đọc, thay đổi chúng không làm thay đổi hành vi model.
- Metric baseline v1 (`submission/reports/eval-v1-417e8368.json`):
  - `n = 20`, `scored = 20`, `judge_coverage = 1.0`
  - `score = 73.3%` (`category_acc = 95.0%`, `priority_acc = 60.0%`, `escalate_acc = 65.0%`)
  - `json_valid_rate = 95.0%`, `tool_error_rate = 0.0%`
  - `p95_latency_ms = 1070.8 ms`, `cost_per_item_usd = $0.000064`
- Field yếu nhất và 2 trace minh họa:
  - Field yếu nhất là **`priority`** (`60.0%`).
  - Trace 1: `238d658e461fe657f9f9d1da06d272ea` (ticket `T003`) — đơn giao tới Vinh đã trễ 5 ngày nhưng model gán `"priority": "P3"` (`priority: false`).
  - Trace 2: `58df8337ead4bda7a247fa1f48cdc173` (ticket `T012`) — màn hình 27 inch bị ướt và hỏng mạch, nhưng model gán `"priority": "P3"` và `"escalate": false` (`priority: false`, `escalate: false`).
  - *(Trace bổ sung: `d3cbcb35aab217036cba185cf914686e` - `T021` tủ lạnh mini bị vỡ hộp móp nhưng gán `P3`).*
- Điều gì xảy ra khi sửa `v1.yaml` sau khi đã đăng ký, và vì sao như vậy là đúng:
  - `run_release` / `eval` so sánh `load_bundle(...).digest` với `digest` lưu trong `release/registry.json`. Nếu sửa trường pinned trong `v1.yaml`, digest tính lại sẽ khác digest đã đăng ký và hệ thống báo lỗi ngay (`File ... đã bị sửa sau khi đăng ký`). Điều này đúng vì **version đã phát hành phải bất biến (immutable)** để rollback luôn khôi phục đúng cấu hình đã từng chạy trên production.

## 4. CP3 — Eval gate

- Lần INCONCLUSIVE:
  - Lệnh: `python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json --candidate submission/reports/eval-v1-limit10-417e8368.json` (log lưu tại `submission/evidence/gate_inconclusive.log`, exit code `2`).
  - Kết quả: `GATE (gate-v1): INCONCLUSIVE`
  - Lý do: `candidate n=10 < min_samples=15`.
- Lần thử với bundle `scratch/v1-temp.yaml` (đổi `temperature: 0.2 -> 0.9`, digest `sha256:a20cae0b039ee835`):
  - Lệnh: `python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json --candidate submission/reports/eval-v1-temp-a20cae0b.json` (log lưu tại `submission/evidence/gate_scratch_temp.log`, exit code `1`).
  - Kết quả: `GATE (gate-v1): FAIL`.
  - Check đạt: `json_valid_rate` (0.9500 >= 0.95), `tool_error_rate` (0.0000 <= 0.05), `p95_latency_ratio` (1.0112 <= 1.3), `cost_ratio` (1.0000 <= 2.0).
  - Check hỏng: `score_drop` = `0.0500` > `0.02` (vì score tụt từ `73.3%` xuống `68.3%`).
- INCONCLUSIVE khác FAIL thế nào, vì sao không được coi là PASS:
  - `FAIL` nghĩa là **đã đủ bằng chứng** nhưng chất lượng/hiệu năng không đạt ngưỡng policy. `INCONCLUSIVE` nghĩa là **chưa đủ bằng chứng** (thiếu mẫu `min_samples`, thiếu độ phủ chấm `min_judge_coverage`, hoặc thiếu metric). Nếu coi `INCONCLUSIVE` là `PASS`, chỉ cần cắt giảm số mẫu hoặc timeout judge là có thể lọt bản lỗi lên production.
- Vì sao `score_drop` so với baseline:
  - Để bắt được lỗi **tụt chất lượng tương đối** ("tụt vài điểm nhưng vẫn nằm trên ngưỡng tuyệt đối"), đảm bảo bản mới không làm xấu đi trải nghiệm hiện tại so với bản đang chạy production.

## 5. CP4 — Candidate và phát hành

- Bạn sửa gì trong `v2.yaml`, nhắm vào điểm yếu nào ở CP2:
  - Trong `release/bundles/v2.yaml` (`sha256:dbf490b35fd8ff6e`, giữ nguyên `model: logix-mini`), mình bổ sung quy tắc phân loại `priority` (`P1`/`P2`/`P3`) và `escalate` rõ ràng vào `prompt`, đồng thời giảm `temperature` từ `0.2` xuống `0.1` để ổn định phân loại — nhắm trực tiếp vào điểm yếu `priority` (60.0%) và `escalate` (65.0%) ở CP2.
- Metric v1 → v2 (`submission/reports/rel-681b8f3fca-baseline.json` và `rel-681b8f3fca-candidate.json`):

| Metric | v1 | v2 |
|---|---|---|
| score | 73.3% | 80.0% |
| category / priority / escalate | 95.0% / 60.0% / 65.0% | 95.0% / 80.0% / 65.0% |
| p95 latency | 1070.8 ms | 1118.0 ms |
| cost / item | $0.000064 | $0.000082 |

- Đánh đổi cost/latency so với giới hạn trong policy:
  - Prompt dài hơn làm `p95_latency` tăng `4.41%` (`p95_latency_ratio = 1.0441 <= 1.3`) và `cost_per_item` tăng `28.12%` (`cost_ratio = 1.2812 <= 2.0`). Cả hai đều nằm trong ngưỡng cho phép của `gate-v1` để đổi lấy mức tăng `+20.0%` cho `priority_acc` (`+6.67%` tổng `score`).
- Release `paused` (judge-timeout 0.3) và `promoted`:
  - `paused`: `release_id = rel-cc98fc7b47` (`judge_coverage = 0.7 < 0.9`), evidence: `submission/reports/rel-cc98fc7b47-{baseline,candidate,gate}.json`. Production giữ nguyên `v1`.
  - `promoted`: `release_id = rel-681b8f3fca`, evidence: `submission/reports/rel-681b8f3fca-{baseline,candidate,gate}.json`. Production chuyển sang `v2`.
- Link PR có check `eval-gate` xanh: https://github.com/TgTrh06/K5-Track2-DAY26-TrinhThanhTung-2A202603456-LLMOps-AgentOps-Release-Observability/pull/1
- So sánh trace v1 và v2 trên cùng một ticket:
  - Ticket `T003`: v1 (`33b97f91d3b337de9fcbd6f1314df2f5`, `priority: false`) → v2 (`c0dec067675c12c4753deb1c2813aa31`, `priority: true`).
  - Ticket `T021`: v1 (`b6203348c2b4bc47cd2fef466c694ec3`, `priority: false`) → v2 (`28d70e0964c5a4ab206d4dfc9cdee11a`, `priority: true`).

## 6. CP5 — Báo cáo sự cố hotfix

- **Timeline** (UTC, từ `release/audit_log.jsonl`):
  - `2026-12-12T11:01:01+00:00` (`rel-681b8f3fca`): `v2` được `promoted` lên `production`.
  - Đồng nghiệp tạo hotfix `release/bundles/v3-hotfix.yaml` (`sha256:05ca18c37f188b88`), mở PR #2 và bị check `eval-gate` chặn đỏ.
  - `2026-12-12T11:03:09+00:00` (`rel-ccd0827fea`): Chạy `release` cho `v3-hotfix` → bị gate `FAIL` và `blocked`, `production` vẫn là `v2`.
  - `2026-12-12T11:03:23+00:00` (`rel-cb9e50b5e2`): Do Sales ép lên gấp, chạy `override-promoted` (`emergency-promotion-v1`, ticket `INC-2601`) → `production` chuyển sang `v3`.
  - Chạy `eval --label production` (`submission/reports/eval-v3-hotfix-05ca18c3.json`) xác nhận regression trên production (`score 71.7%`).
  - `2026-12-12T11:03:30+00:00` (`rel-379144474e`): Thực hiện `rollback` về `v2` → `production` khôi phục về `v2`.
- **Thay đổi trong hotfix** (`diff` với v2):
  - Trường pinned thay đổi: `params` — `temperature` tăng từ `0.1` lên `1.0` (`max_tokens` giữ nguyên `256`).
- **Nguyên nhân gốc** và chuỗi bằng chứng:
  - Tăng `temperature` lên `1.0` làm mô hình sinh ngẫu nhiên cao, phá vỡ tính nhất quán của việc gán `priority` và `category`/`escalate`.
  - Biểu hiện trên trace Langfuse của `v3-hotfix`:
    - `779e8f40cbc4111b422c4ea6670fe3b6` (`T003`): trễ 5 ngày nhưng tụt về `"priority": "P3"` (`priority: false`, v2 đã đúng).
    - `c9bfe080c65fa2961eb77b4ef04ed031` (`T021`): tủ lạnh mini vỡ nhưng tụt về `"priority": "P3"` (`priority: false`, v2 đã đúng).
    - `b80aa0d159d32de0dc2558cc4d46c16d` (`T056`): sai cả `category` (`category: false`).
  - Check gate hỏng: `score_drop = 0.0833 > 0.02` (`score` tụt từ `80.0%` xuống `71.7%`, trong đó `priority_acc` tụt từ `80.0%` xuống `65.0%`).
- **Nếu policy chỉ có ngưỡng tuyệt đối**, lỗi này có bị bắt không?
  - **Không.** Trong `rel-ccd0827fea-gate.json`, cả hai ngưỡng tuyệt đối đều đạt: `json_valid_rate = 0.9500 >= 0.95` và `tool_error_rate = 0.0000 <= 0.05`. Nếu không có `score_drop` tương đối so với baseline `v2`, bản lỗi `v3-hotfix` đã lọt qua gate.
- **Override:**
  - `name = emergency-promotion-v1`, `reason = "Sales yeu cau day gap trong dem theo ticket su co"`, `ticket = "INC-2601"`.
  - Kiểm soát override: chỉ cho phép các tên override nằm trong whitelist `allowed_overrides`, bắt buộc kèm `reason` + `ticket` hợp lệ, ghi audit đầy đủ, giới hạn quyền người được phép override (on-call/lead) và bắt buộc theo dõi trace ngay sau override để rollback kịp thời nếu có regression.
- **Rollback:**
  - Lệnh: `python src/run.py rollback --to-version 2 --reason "Regression tren production sau override v3-hotfix (temperature 1.0)" --ticket INC-2601`.
  - Thời gian thực hiện: tức thì (< 1 giây, không cần chạy lại eval hay build/deploy code).
  - Nhanh hơn rollback code vì bundle đã bất biến và lưu sẵn trong registry; rollback chỉ là **dời con trỏ/nhãn `production`** về `v2` (`sha256:dbf490b35fd8ff6e`).
- **Phòng ngừa:**
  - Chặn merge PR có check `eval-gate` đỏ bằng branch protection rule; cảnh báo hoặc giới hạn `temperature` tối đa (ví dụ `<= 0.3`) cho tác vụ phân loại có cấu trúc; gắn cảnh báo tự động khi thực hiện `override-promoted`.
- Link PR có check `eval-gate` đỏ: https://github.com/TgTrh06/K5-Track2-DAY26-TrinhThanhTung-2A202603456-LLMOps-AgentOps-Release-Observability/pull/2

## 7. Bonus

- **B1 — Canary (`src/lab/canary.py`, `tests/test_my_canary.py`):**
  - Hai test tự viết kiểm tra: (1) tăng tỉ lệ canary từ 10% lên 90% không làm session đang mở ở `stable` bị đổi sang `canary` giữa chừng; (2) khi `abort()`, các session đang ở `canary` tiếp tục giữ `canary` cho tới khi `end_session` (drain có kiểm soát), còn mọi session mới đi `stable`.
  - Vì sao hash ổn định theo `session_id` vẫn chưa đủ: nếu mỗi lượt hội thoại lại lấy `bucket(session_id) < canary_percent` hiện tại, khi tăng `canary_percent` (ví dụ 5% → 25%), các session có bucket từ 5..24 đang chạy ở `stable` sẽ bị nhảy sang `canary` ngay giữa cuộc hội thoại. Do đó cần lưu assignment cố định cho từng `session_id` ngay ở lượt đầu tiên.
- **B2 — Drift (`src/lab/drift.py`, `submission/evidence/drift.log`):**
  - `PSI = 0.5244` → mức **`drift`** (`> 0.2`), do mùa cao điểm tỉ lệ `giao_tre` tăng mạnh từ `30.0%` lên `57.5%`, còn `hang_hong` giảm từ `25.0%` xuống `5.0%`.
  - Ảnh hưởng tới metric production dù bundle không đổi: khi chạy `v1` trên `--dataset peak` (`submission/reports/eval-v1-peak-417e8368.json`), `score` giảm từ `73.3%` xuống `70.0%` (`category_acc` giảm từ `95.0%` xuống `75.0%`, `json_valid_rate` từ `95.0%` xuống `90.0%`).
  - Đề xuất ngưỡng cảnh báo: đặt cảnh báo nhẹ (warning) ở mức `watch` (`PSI >= 0.1` duy trì trên cửa sổ đủ lớn, ví dụ tối thiểu 100–200 ticket hoặc 1 giờ) và cảnh báo hành động (alert) khi `PSI > 0.2` để tránh báo động giả do biến động mẫu nhỏ.

## 8. Khó khăn và cách xử lý

- Khi chạy `eval --bundle ... --limit 10` và `eval --dataset peak` trên cùng bundle `v1.yaml`, file report đầu ra trùng tên `eval-v1-417e8368.json` sẽ bị ghi đè. Cách xử lý: tách bản test `limit 10` sang `scratch/v1-limit10.yaml`, sao lưu report peak sang `submission/reports/eval-v1-peak-417e8368.json`, và chạy lại `eval --label production` để giữ nguyên bản baseline chuẩn 20 mẫu.
- Khi dùng `eval-gate` trên GitHub Actions, nhánh `main` cần giữ `production` ở phiên bản trước khi mở PR cho `v2.yaml` hoặc `v3-hotfix.yaml` để workflow so sánh đúng baseline hiện tại.

## 9. Tự đánh giá

- Điểm tự chấm theo `RUBRIC.md`:
  - C1 (10đ): 10/10 (đủ code TODO 2–7, chạy ra trace Langfuse, giải thích `run_async`).
  - C2 (15đ): 15/15 (`compute_digest` pass test, `registry.json` & baseline v1 khớp, xác định đúng `priority` yếu nhất kèm trace id).
  - C3 (25đ): 25/25 (`decide` pass test, đủ 2 log `INCONCLUSIVE` và `FAIL`, giải thích đúng).
  - C4 (20đ): 20/20 (`decide_and_record` pass test, `v2.yaml` PASS gate cải thiện `priority` +20%, đủ `paused` + `promoted`, PR #1 xanh).
  - C5 (20đ): 20/20 (PR #2 đỏ, `blocked` -> `override-promoted` -> `eval` -> `rolled-back` về v2, phân tích đủ nguyên nhân gốc & trace).
  - C6 (10đ): 10/10 (đầy đủ báo cáo, checklist, không lộ `.env`).
  - Bonus B1 + B2 (+10đ): 10/10 (`canary.py` + `test_my_canary.py`, `drift.py` + log PSI + eval peak).
- Điều học được nhiều nhất: Cách thiết kế release unit bất biến bằng content digest, vai trò của relative eval gate (`score_drop`) trong việc bắt regression mà ngưỡng tuyệt đối bỏ sót, và quy trình rollback tức thì bằng cách dời nhãn thay vì deploy lại code.

## 10. Tài liệu tham khảo

- Tài liệu bài giảng Day26 & `README.md`, `CHECKPOINTS.md`, `RUBRIC.md`, `RULES.md` của repo.
- Công cụ AI đã dùng: Trợ lý AI Antigravity hỗ trợ cài đặt các hàm TODO (`part1_adk_tracing.py`, `bundle.py`, `gate.py`, `release.py`, `canary.py`, `drift.py`), thiết kế `v2.yaml`, chạy CLI kiểm thử và tổng hợp số liệu báo cáo.

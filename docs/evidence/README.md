# Evidence (tham khảo lịch sử)

Thư mục này chứa evidence sinh ở một môi trường khác (Python 3.13, dbt-core 1.12.5) nên **chỉ mang tính tham khảo lịch sử**. Stack chính thức của repo là Python 3.10 trong Docker image và dbt-core 1.10.15 / dbt-postgres 1.10.0 (xem [docs/VALIDATION.md](../VALIDATION.md)).

| File | Nội dung |
|---|---|
| `summary.json` | Tóm tắt lần chạy cũ (raw tickers, phân loại, phiên bản) |
| `airflow-runtime-data.json` | Batch, captured_at, published_at, số hàng fresh |
| `airflow-success.png` | Ảnh chụp DAG run thành công (môi trường cũ) |
| `airflow-dbt-build.log`, `live-build.log`, `freshness.log` | Log build/freshness mẫu |
| `fixture-test.log`, `fixture-test-results.json`, `live-test-results.json` | Kết quả test fixture/live mẫu |
| `latest_tickers.csv`, `market_overview.csv`, `symbol_history.csv`, `publication_status.csv` | Trích xuất GA mẫu |
| `mcp-validation*.json`, `mcp-desktop-validation*.json`, `*.stderr.log` | Log kiểm chứng Power BI MCP (tùy chọn, không thuộc runtime mặc định) |

Để sinh evidence mới theo stack chính thức, chạy DAG qua Airflow rồi xem `docs/VALIDATION.md`. Sơ đồ hiện hành (architecture, data lineage, tech stack) nằm trong [`docs/assets/`](../assets/).

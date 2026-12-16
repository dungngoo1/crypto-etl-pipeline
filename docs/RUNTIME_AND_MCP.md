# Xác nhận Runtime: Docker, Airflow, PostgreSQL và Streamlit

## Stack runtime chính thức

1. **PostgreSQL (`postgres-warehouse`, port `127.0.0.1:5433`):** lưu trữ 5 schema `bronze`, `silver`, `gold`, `ga_candidate`, `ga`.
2. **Apache Airflow 2.8.1 (`airflow-webserver` port `127.0.0.1:8080`, `airflow-scheduler`, `LocalExecutor`):** chạy DAG `crypto_medallion_elt_pipeline` theo lịch `@hourly` với thứ tự:
   `extract_and_load_bronze` → `source_freshness` → `build_and_test_medallion` → `publish_ga`.
3. **dbt-core 1.10.15 / dbt-postgres 1.10.0 (`/opt/dbt`):** build và kiểm thử các tầng Silver, Gold và `ga_candidate`; log/target mỗi run được ghi vào volume `airflow_logs` (`/opt/airflow/logs/dbt/<sanitized-run-id>/`).
4. **Streamlit (`dashboard/app.py`):** đọc trực tiếp release đã kiểm chứng từ schema `ga` (`publication_status`, `market_overview`, `latest_tickers`, `symbol_history`).

## Lệnh kiểm tra nhanh trên Docker

```bash
cp .env.example .env   # chỉ chạy khi chưa có .env; sửa credentials trước khi khởi động
docker compose up -d --build
docker compose ps -a
docker compose exec -T airflow-scheduler airflow dags list-import-errors --output json
docker compose exec -T airflow-scheduler airflow dags list-runs -d crypto_medallion_elt_pipeline
```

Đối chiếu dữ liệu đã publish trong PostgreSQL:

```sql
SELECT p.batch_id, p.captured_at, p.published_at, b.ticker_count,
       (SELECT count(*) FROM bronze.raw_crypto_tickers r WHERE r.batch_id = p.batch_id) AS raw_rows,
       (SELECT count(*) FROM gold.fact_market_metrics f WHERE f.batch_id = p.batch_id) AS gold_rows,
       (SELECT count(*) FROM ga.latest_tickers) AS analytics_rows,
       (SELECT count(DISTINCT batch_id) FROM ga.symbol_history) AS history_batches
FROM ga.publication_status p
JOIN bronze.ingestion_batches b USING (batch_id);
```

Chạy dashboard Streamlit local kết nối tới `localhost:5433`:

```bash
set -a && . ./.env && set +a
WAREHOUSE_HOST=localhost WAREHOUSE_PORT=5433 streamlit run dashboard/app.py
```

Trên Windows PowerShell, có thể dùng script chẩn đoán sẵn có:

```powershell
.\scripts\verify_runtime.ps1
.\scripts\verify_runtime.ps1 -StartPipeline
```

---

## Tùy chọn: Power BI Desktop / Authoring MCP (không thuộc runtime mặc định)

Power BI không nằm trong runtime mặc định hay CI mặc định của repo; Streamlit là lớp serving chính thức. Nếu cần sinh lại project PBIP/PBIR để mở thử trên Windows PowerShell / Power BI Desktop:

```bash
python scripts/build_powerbi.py
python scripts/validate_powerbi.py
```

Nếu dùng Microsoft Power BI Modeling MCP local trên Windows, truyền `--accept-eula` chỉ sau khi đã đồng ý [EULA Microsoft](https://github.com/microsoft/powerbi-modeling-mcp/blob/main/EULA.txt):

```powershell
python scripts/check_powerbi_mcp.py --server "C:/path/to/powerbi-modeling-mcp.exe" --accept-eula
```

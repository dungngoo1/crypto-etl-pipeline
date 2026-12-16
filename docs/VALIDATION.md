# Kết quả kiểm chứng

Tài liệu này ghi cách kiểm chứng pipeline và trạng thái evidence. Evidence cũ trong
`docs/evidence/` được tạo ở môi trường khác (Python 3.13, dbt-core 1.12.5) nên chỉ
mang tính tham khảo lịch sử; stack chính thức của repo là Python 3.10 trong Docker
image và dbt-core 1.10.15 / dbt-postgres 1.10.0.

## Kiểm chứng tự động

```bash
ruff check scripts tests dags dashboard --select E9,F63,F7,F82
python -m unittest discover -s tests -v
dbt parse --project-dir dbt_project --profiles-dir dbt_project --vars '{"batch_id":"fixture__integration"}'
python scripts/smoke_pipeline.py   # chỉ chạy trên database disposable đã init
```

Smoke pipeline kiểm tra: idempotency khi nạp lại cùng batch, coverage Bronze,
không cộng quote volume khác quote asset, giữ mili giây timestamp, chặn publish
batch chưa commit, rollback GA khi lỗi giữa publish, quality gate chặn giá âm,
chặn publish lùi batch cũ và candidate ba mart lệch nhau.

## Kiểm chứng Docker/Airflow

```bash
cp .env.example .env   # sửa mật khẩu local trước khi chạy
docker compose up -d --build
docker compose ps
```

Sau đó unpause DAG `crypto_medallion_elt_pipeline`, trigger một run và kiểm tra
`SELECT * FROM ga.publication_status;` trước khi mở Streamlit.

Lưu ý bind mount: `dbt_project` mount từ host có thể không ghi được bởi user
`airflow` (uid 50000) trong container. DAG vì vậy truyền `--log-path` và
`--target-path` trỏ vào volume `airflow_logs` cho cả `source freshness` và
`dbt build`; không cần `chmod` thư mục host.

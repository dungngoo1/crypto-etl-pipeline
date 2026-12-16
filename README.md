# Crypto Market Data ELT Pipeline

**English summary:** An hourly ELT pipeline captures every ticker returned by Binance Spot's 24-hour endpoint, preserves raw snapshots in PostgreSQL, validates transformations with dbt, and publishes a validated analytics serving layer consumed by Streamlit.

Pipeline thu thập **toàn bộ tickers API Binance Spot trả về**, không dùng watchlist. Dữ liệu đi qua **Bronze → Silver → Gold → GA**, điều phối bằng Airflow. GA là tầng tổng hợp/phục vụ phân tích sau Gold theo thiết kế của dự án; đây là phần mở rộng, không phải tầng bắt buộc của Medallion.

## Kiến trúc hệ thống

![Kiến trúc all-ticker ELT: Binance → Bronze → Silver → Gold → GA → Streamlit](docs/assets/architecture.png)

<sub>Sơ đồ gốc có thể chỉnh sửa: [`docs/assets/architecture.svg`](docs/assets/architecture.svg) · tạo lại bằng `python scripts/draw_architecture.py`.</sub>

```mermaid
flowchart LR
    A["Binance /ticker/24hr<br/>All returned tickers"] --> I["Python ingestion<br/>Immutable logical batch"]
    E["Binance /exchangeInfo<br/>Base, quote, status"] --> I
    I --> B[("Bronze<br/>Raw JSON + metadata + batch manifest")]
    B --> F{"Source freshness"}
    F --> S[("Silver<br/>Typed data + eligibility reason")]
    S --> G[("Gold<br/>Pair dimension + snapshot fact")]
    G --> C[("GA candidate<br/>Overview, latest, history")]
    C --> T{"dbt build + tests pass"}
    T --> P["Publish in one PostgreSQL transaction"]
    P --> GA[("GA<br/>Last successful release")]
    GA --> BI["Streamlit<br/>Snapshot + history + coverage"]
```

Nếu ingestion, freshness hoặc dbt build thất bại, Airflow không chạy bước publish. Streamlit tiếp tục đọc release GA thành công trước đó; card tuổi snapshot giúp nhận ra dữ liệu cũ. **Chưa có SMTP/Slack/on-failure notification**; lỗi được thể hiện qua trạng thái task và logs Airflow.

## Data lineage (từ API đến biểu đồ)

![Data lineage: bảng, grain, khóa và cổng kiểm soát từ Binance Spot API qua Bronze, Silver, Gold, GA candidate, GA đến Streamlit](docs/assets/data-lineage.png)

<sub>Sơ đồ gốc có thể chỉnh sửa: [`docs/assets/data-lineage.svg`](docs/assets/data-lineage.svg) · tạo lại bằng `python scripts/draw_architecture.py`.</sub>

Mỗi cột trong lineage đối chiếu trực tiếp với model/thư viện thật trong repo:

| Chặng | Nguồn dữ liệu | Khóa / grain | Cổng kiểm soát |
|---|---|---|---|
| 01 · Source | `scripts/ingest_market_data.py` gọi `GET /api/v3/ticker/24hr` + `GET /api/v3/exchangeInfo` | mỗi `symbol` trả về (Spot) | không truyền `symbol`; giữ mọi bản ghi kể cả inactive |
| 02 · Bronze | `bronze.raw_crypto_tickers` + `bronze.ingestion_batches` | PK `(symbol, batch_id)` | raw + manifest commit cùng transaction; `ON CONFLICT DO NOTHING`; freshness 75m warn / 120m err |
| 03 · Silver | `silver.stg_crypto_tickers` | `(symbol, batch_id)` | ép kiểu, giữ mili giây, gắn `is_analytics_eligible` + `exclusion_reason`; test grain & coverage |
| 04 · Gold | `gold.dim_tokens` + `gold.fact_market_metrics` | `token_key = md5(symbol)`; `metric_key = md5(len:symbol:batch_id)` | FK fact→dim, not-null, unique, dải giá trị |
| 05 · GA candidate | `ga_candidate.{latest_tickers,market_overview,symbol_history}` | symbol / (batch_id, quote) / (symbol, batch_id) | `dbt build` + test; `check_requested_batch`; fail thì `publish_ga` không chạy |
| 06 · GA → Streamlit | `ga.*` + `ga.publication_status` | release đang phục vụ (singleton) | publish 1 transaction DELETE+INSERT; Streamlit chỉ đọc `ga`, cảnh báo snapshot > 120 phút |

Các bảo đảm lineage (batch immutability, eligibility & grain, atomic publish, serving isolation) được vẽ chi tiết ở dải dưới cùng của sơ đồ.

## Phạm vi dữ liệu và ý nghĩa snapshot

- Gọi `GET /api/v3/ticker/24hr` không truyền `symbol`/`symbols`, không lọc watchlist. Giữ **mọi bản ghi trả về**, kể cả cặp inactive/giá bằng 0.
- `GET /api/v3/exchangeInfo` cung cấp `baseAsset`, `quoteAsset`, status và quyền spot. Không suy luận quote bằng cách cắt hậu tố USDT.
- “All tickers” ở đây là toàn bộ phản hồi endpoint Binance Spot; không bao gồm Binance Futures hoặc mọi tài sản trên mọi sàn.
- Một ticker là **cặp giao dịch**: BTCUSDT và BTCUSDC là hai cặp khác nhau.
- Các số đo 24h là **rolling window**, không phải ngày lịch hay volume của riêng giờ chạy. Không cộng volume giữa các giờ; không dựng OHLC ngày chính xác từ các snapshot này.
- Đây là dữ liệu hiện tại lúc gọi API, không phải dữ liệu lịch sử tại logical date của Airflow. `catchup=False`; không dùng task này để backfill.
- Một lần gọi không bảo đảm mọi cặp có cùng `closeTime`. Dữ liệu raw giữ nguyên timestamp từng cặp.

## Các tầng dữ liệu

| Tầng / Bảng | Grain | Nội dung |
|---|---|---|
| Bronze `raw_crypto_tickers` | symbol + batch_id | Raw ticker JSON, metadata JSON, thời gian batch và ingestion |
| Bronze `ingestion_batches` | batch_id | Manifest chỉ commit khi toàn bộ snapshot đã nạp |
| Silver `stg_crypto_tickers` | symbol + batch_id | Ép kiểu, giữ mili giây, asset metadata, lý do loại khỏi phân tích |
| Gold `dim_tokens` | symbol | Dimension cặp giao dịch; giữ tên cũ để dễ đối chiếu phiên bản trước |
| Gold `fact_market_metrics` | symbol + batch_id | Toàn bộ snapshot đã chuẩn hóa, khóa metric MD5 ổn định |
| GA `latest_tickers` | symbol trong batch được publish | Cặp đủ điều kiện, xếp hạng tăng/giảm và quote volume |
| GA `market_overview` | batch_id + quote_asset | Coverage, breadth và rolling volume theo từng quote |
| GA `symbol_history` | symbol + batch_id | Chuỗi giá/biến động của các snapshot đủ điều kiện |
| GA `publication_status` | một hàng | Batch, captured_at và published_at của release đang phục vụ |

`ga_candidate` là schema kỹ thuật để dbt build/test. Streamlit là consumer chính thức và chỉ đọc `ga`; Power BI không nằm trong runtime mặc định.

```mermaid
erDiagram
    DIM_TOKENS ||--o{ FACT_MARKET_METRICS : token_key
    DIM_TOKENS {
        text token_key PK
        text symbol
        text base_asset
        text quote_asset
    }
    FACT_MARKET_METRICS {
        text metric_key PK
        text token_key FK
        text symbol
        text batch_id
        timestamptz ingested_at
        numeric current_price
        numeric volume_quote_24h
        boolean is_analytics_eligible
    }
    FACT_MARKET_METRICS ||--o{ LATEST_TICKERS : symbol_batch
    FACT_MARKET_METRICS ||--o{ SYMBOL_HISTORY : symbol_batch
    LATEST_TICKERS {
        text symbol PK
        text batch_id
        text quote_asset
        int gain_rank
        int volume_rank
    }
    SYMBOL_HISTORY {
        text symbol PK
        text batch_id PK
        numeric current_price
        numeric price_change_percent_24h
    }
    MARKET_OVERVIEW {
        text batch_id PK
        text quote_asset PK
        int returned_pairs
        int active_pairs
        int excluded_pairs
    }
    PUBLICATION_STATUS {
        text batch_id PK
        timestamptz captured_at
        timestamptz published_at
    }
```

### Chất lượng và điều kiện phân tích

Silver/Gold giữ tất cả tickers để kiểm tra coverage; không xóa âm thầm các bản ghi bị loại khỏi GA. `exclusion_reason` có thể là `missing_metadata`, `inactive`, `nonpositive_price`, `no_activity`.

GA latest/history chỉ gồm cặp có metadata đầy đủ, status TRADING, cho phép spot, giá > 0, số giao dịch và quote volume > 0. API rỗng, trùng symbol hoặc thiếu ticker của cặp spot đang TRADING làm ingestion fail. Thay đổi listing giữa hai request có thể gây fail tạm thời; Airflow retry thay vì công bố một batch thiếu dữ liệu.

dbt kiểm tra khóa unique/not-null, quan hệ fact-dim, grain Silver/GA, đối chiếu số hàng với manifest, phạm vi số đo và batch GA cần publish. Source freshness cảnh báo sau 75 phút, lỗi sau 120 phút; đo thời gian **nạp nguồn**, không thay thế kiểm tra timestamp từng ticker.

## Điểm nổi bật và design decisions

- **Retry idempotent:** Airflow truyền `run_id` làm `batch_id`. Một batch đã commit là immutable; retry giữ snapshot gốc và không gọi lại API. Raw rows và manifest commit trong cùng transaction. Chạy mới với batch ID khác tạo một snapshot mới.
- **Thời gian tách biệt:** `batch_timestamp` là nhãn lịch chạy, `ingested_at` là thời gian thu thập thực tế, `snapshot_timestamp` là `closeTime` từ API.
- **MD5 surrogate key:** dimension băm symbol, fact băm symbol + batch ID theo định dạng xác định. Đây là khóa kỹ thuật gọn và tái lập; không dùng để bảo mật và không tuyên bố không thể collision. Test unique vẫn bắt buộc.
- **ELT:** Bronze giữ payload để audit/reprocess; SQL/dbt xử lý kiểu dữ liệu, liên kết và kiểm thử.
- **Full table materialization:** dễ kiểm tra, phù hợp demo. Lịch sử tăng khoảng số tickers × số batch. Chưa chuyển incremental; cần retention/partitioning và benchmark trước khi mở rộng.
- **Một DAG run hoạt động:** `max_active_runs=1` tránh các lần rebuild dbt chồng nhau. Không chạy quy trình CLI thủ công đồng thời với DAG.
- **Publish GA:** thay nội dung ba bảng serving trong một transaction. Khi lỗi, rollback giữ release trước. Dùng DELETE thay TRUNCATE để giữ tính nhất quán cho reader theo MVCC. Đây là lựa chọn đơn giản, tốn ghi lại lịch sử; chưa phải cơ chế publish tối ưu cho warehouse lớn.
- **Đơn vị đo:** chỉ tổng hợp quote volume trong cùng quote asset. Không có bước quy đổi BTC/EUR/USDT về USD và không có dữ liệu market cap.

## Tech stack

![Logo và vai trò các công nghệ: Binance, Python, Airflow, PostgreSQL, dbt, Docker, GitHub Actions, Streamlit](docs/assets/tech-stack.png)

<sub>Sơ đồ gốc có thể chỉnh sửa: [`docs/assets/tech-stack.svg`](docs/assets/tech-stack.svg) · tạo lại bằng `python scripts/draw_architecture.py`.</sub>


| Thành phần | Phiên bản / cách dùng |
|---|---|
| Python | 3.10 trong image Airflow |
| Airflow | 2.8.1, LocalExecutor |
| dbt-core / dbt-postgres | 1.10.15 / 1.10.0, virtualenv riêng `/opt/dbt` |
| PostgreSQL | 15 |
| Dependencies ingestion | requests 2.31.0, psycopg2-binary 2.9.9 |
| Serving | Streamlit dashboard, đọc release từ PostgreSQL `ga` |

Giữ Airflow theo phiên bản repo ban đầu để giới hạn phạm vi thay đổi. Không xem cấu hình demo này là cấu hình production đã được harden. Các dependency chính được ghim; toàn bộ dependency bắc cầu chưa được khóa bằng lockfile.

## Cấu trúc thư mục

```text
dags/crypto_elt_pipeline.py
scripts/
  ingest_market_data.py       # all tickers + exchange metadata
  init_warehouse.sql         # database mới
  migrate_v2.sql             # giữ nguyên Bronze cũ trong bảng legacy
  publish_ga.py               # transaction publish GA
  smoke_pipeline.py           # integration test với dữ liệu giả lập
  build_powerbi.py             # artifact Power BI tùy chọn, không cần cho runtime mặc định
  validate_powerbi.py          # kiểm tra schema Power BI tùy chọn, không chạy trong CI mặc định
dashboard/
  app.py                       # Streamlit dashboard chính thức
  charts.py                    # Biểu đồ Altair + formatters (độc lập để test)
  requirements.txt             # Dependencies cho dashboard
.streamlit/config.toml         # Theme mặc định (light) và toolbar gọn
dbt_project/
  models/{silver,gold,ga}/
  tests/
powerbi/                       # sinh bởi scripts/build_powerbi.py (không commit), tùy chọn
docs/                          # data dictionary, runtime, validation, screenshots
  assets/                      # architecture / data-lineage / tech-stack (SVG + PNG) + icons
  evidence/                    # evidence tham khảo lịch sử (xem evidence/README.md)
tests/                         # unit tests (DAG, ingestion, logging, config, charts)
.github/workflows/ci.yml
Dockerfile
docker-compose.yml
.env.example
requirements*.txt
```

## Triển khai local — database mới

Yêu cầu Docker Desktop/Engine đang chạy với Linux containers, Docker Compose v2 và đủ tài nguyên cho Airflow/PostgreSQL.

PowerShell:

```powershell
Copy-Item .env.example .env
# Sửa các giá trị local trong .env trước khi chạy.
docker compose up -d --build
docker compose ps
```

Bash dùng `cp .env.example .env`. Không commit `.env`. Mật khẩu metadata Airflow được chèn vào URL kết nối; dùng giá trị URL-safe theo ghi chú trong example.

- Airflow: [localhost:8080](http://localhost:8080), user/password lấy từ `.env`.
- PostgreSQL cho Streamlit: `localhost:5433`, database/user/password lấy từ `.env`.
- Các port chỉ bind vào localhost.
- Trong Airflow, unpause DAG `crypto_medallion_elt_pipeline`, rồi Trigger DAG để chạy ngay.
- Sau khi task `publish_ga` thành công, chạy dashboard bằng `streamlit run dashboard/app.py`.

### Nâng cấp từ phiên bản watchlist cũ

**Không xóa volume để nâng cấp.** Backup database trước. Nếu volume warehouse đã tồn tại, script init của Postgres không tự chạy lại. Giữ user/password/database cũ trong `.env` vì thay biến môi trường không tự đổi credentials của volume hiện hữu.

Khi DAG cũ đã dừng chạy, chạy migration đầy đủ:

```bash
docker compose up -d postgres-warehouse
docker compose cp scripts/migrate_v2.sql postgres-warehouse:/tmp/migrate_v2.sql
docker compose cp scripts/init_warehouse.sql postgres-warehouse:/tmp/init_warehouse.sql
docker compose exec -T postgres-warehouse sh -c 'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f /tmp/migrate_v2.sql'
docker compose up -d --build
```

Migration giữ raw cũ trong `bronze.raw_crypto_tickers_legacy`, tạo bảng all-ticker mới. Không gán giả metadata/batch cho lịch sử watchlist cũ; lịch sử GA mới bắt đầu từ lần thu thập mới đầu tiên. Xem [giải thích thay đổi](docs/CHANGES_EXPLAINED.md).

## Kiểm thử và vận hành

Chạy cả pipeline bằng Airflow là cách được khuyến nghị. Khi cần chạy CLI, pause DAG trước và dùng cùng batch ID cho mọi bước:

```bash
docker compose exec airflow-scheduler python /opt/airflow/scripts/ingest_market_data.py --batch-id manual_demo_001
docker compose exec airflow-scheduler bash -c 'cd /opt/airflow/dbt_project && /opt/dbt/bin/dbt source freshness --profiles-dir .'
docker compose exec airflow-scheduler bash -c 'cd /opt/airflow/dbt_project && /opt/dbt/bin/dbt build --profiles-dir . --vars "{batch_id: manual_demo_001}"'
docker compose exec airflow-scheduler python /opt/airflow/scripts/publish_ga.py --batch-id manual_demo_001
```

Chỉ publish khi freshness/build vừa chạy thành công. Muốn lấy snapshot mới, dùng batch ID mới. Xem logs:

```bash
docker compose logs --tail 100 airflow-scheduler
```

Query xác nhận:

```sql
SELECT * FROM ga.publication_status;
SELECT quote_asset, returned_pairs, active_pairs, excluded_pairs
FROM ga.market_overview
WHERE batch_id = (SELECT batch_id FROM ga.publication_status)
ORDER BY active_pairs DESC;

SELECT symbol, current_price, price_change_percent_24h, volume_quote_24h
FROM ga.latest_tickers
WHERE quote_asset = 'USDT'
ORDER BY volume_rank
LIMIT 10;
```

Unit tests: `python -m unittest discover -s tests -v`. CI chạy lint Python và integration test với PostgreSQL 15, dữ liệu giả lập tách khỏi dữ liệu thị trường thật. Script smoke chỉ chạy trên database disposable đã init.

### Reliability guarantees và runbook chạy lại

Pipeline được thiết kế theo execution contract sau:

```text
run_id -> batch_id -> Bronze immutable -> dbt build/tests -> GA candidate -> atomic GA publish
```

| Tình huống | Hành vi đảm bảo |
|---|---|
| Airflow retry cùng `run_id` | Ingestion kiểm tra `bronze.ingestion_batches`; batch đã commit được giữ nguyên, không insert snapshot thứ hai |
| Timeout, connection error, HTTP 429/5xx | Requests retry hữu hạn; Airflow retry thêm với exponential backoff, tối đa 2 lần và delay tối đa 15 phút |
| Payload rỗng, trùng symbol, thiếu active Spot ticker | Fail ngay, không retry vô hạn và không publish |
| dbt quality/freshness failure | `publish_ga` không chạy; raw/Silver vẫn có evidence để điều tra |
| Lỗi giữa lúc GA publish | PostgreSQL rollback toàn transaction; `ga.publication_status` vẫn trỏ tới release thành công trước đó |

Mỗi log Python có JSON context tối thiểu gồm `batch_id`, `stage`, `status`, `record_count` hoặc `error_type`; payload và secret không ghi vào log. Với Airflow, dbt lưu `manifest.json` và `run_results.json` dưới `/opt/airflow/logs/dbt/<sanitized-run-id>/build_target/`, còn CI upload `dbt_project/target/` khi có artifact.

Khi cần chạy lại:

1. Nếu task của một DagRun thất bại, retry/clear task trong **chính DagRun đó** để giữ nguyên `run_id`/`batch_id` và snapshot semantics.
2. Không trigger một DagRun mới để “retry cùng batch”; run mới có `batch_id` mới và là snapshot mới.
3. Với CLI, pause DAG trước, dùng cùng `--batch-id` cho ingestion, dbt và publish; chạy lại publish chỉ sau khi `dbt build` thành công.
4. Kiểm tra release hiện tại bằng `SELECT * FROM ga.publication_status;` trước và sau khi xử lý lỗi.

Phạm vi portfolio này chưa bao gồm alerting service, cloud secrets manager, production TLS, incremental dbt materialization, partitioning hoặc backup/PITR. Đây là các bước mở rộng sau khi reliability core được chứng minh bằng test.

## Dashboard Streamlit

Streamlit là serving và visualization layer chính thức của portfolio. Dashboard đọc release đã được kiểm tra từ schema `ga`; không gọi Binance trực tiếp và không đọc `ga_candidate`.

Chạy sau khi PostgreSQL có ít nhất một batch đã publish:

```bash
streamlit run dashboard/app.py
```

Các ảnh bên dưới được chụp trực tiếp từ ứng dụng Streamlit chạy với dữ liệu live trong PostgreSQL `ga` (cửa sổ 2720 px, chế độ xem 3 tab); chúng chỉ dùng để minh họa giao diện và không thay thế việc chạy ứng dụng.

- **Tổng quan thị trường:** chọn quote asset, chuyển đổi bảng màu (hỗ trợ chế độ an toàn mù màu), KPI release & độ rộng thị trường, biểu đồ phân bố thay đổi 24h, top tăng/giảm mạnh nhất (trong top 100 volume) và top 10 theo quote volume.
- **Lịch sử theo batch (`ga.symbol_history`):** chọn cặp giao dịch trong quote đang lọc để theo dõi diễn biến giá và biến động rolling 24h qua các snapshot đã publish.
- **Bảng số liệu & Coverage:** bảng coverage toàn bộ quote asset (`ga.market_overview`) cùng bảng Top 10 theo quote volume, Top 10 tăng và Top 10 giảm mạnh nhất.
- Không cần API key Binance; chỉ kết nối PostgreSQL GA bằng credentials local.

![Streamlit Dashboard — Tổng quan thị trường: KPI release, độ rộng thị trường, phân bố thay đổi 24h, top tăng/giảm và top 10 quote volume](docs/dashboard_1.png)

![Streamlit Dashboard — Lịch sử theo batch (ga.symbol_history): diễn biến giá và biến động rolling 24h của cặp BTCUSDT qua các snapshot](docs/dashboard_2.png)

![Streamlit Dashboard — Bảng số liệu & Coverage theo quote asset, Top 10 quote volume và Top 10 tăng/giảm mạnh nhất](docs/dashboard_3.png)


## Tài liệu và nguồn

- [Data dictionary](docs/DATA_DICTIONARY.md)
- [Data lineage diagram (SVG/PNG)](docs/assets/data-lineage.svg) và [evidence tham khảo](docs/evidence/README.md)
- [Các sửa đổi và lý do](docs/CHANGES_EXPLAINED.md)
- [Kết quả kiểm chứng](docs/VALIDATION.md)
- [Xác nhận runtime Docker, Airflow và Streamlit](docs/RUNTIME_AND_MCP.md)
- [Binance REST API](https://github.com/binance/binance-spot-api-docs/blob/master/rest-api.md)
- [Streamlit documentation](https://docs.streamlit.io/)
- [PostgreSQL documentation](https://www.postgresql.org/docs/)

## Tác giả

Ngô Quốc Dũng · [GitHub](https://github.com/dungngoo1) · [LinkedIn](https://linkedin.com/in/quocdungngo/)

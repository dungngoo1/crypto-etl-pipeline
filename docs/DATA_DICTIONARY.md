# Data dictionary

## Các khóa và thời gian

| Cột | Kiểu PostgreSQL | Ý nghĩa |
|---|---|---|
| symbol | text | Cặp giao dịch Binance, có thể Unicode; không phải coin ID |
| batch_id | text | Airflow run_id hoặc ID thủ công; định danh batch immutable |
| batch_timestamp | timestamptz | Nhãn lịch chạy; Airflow truyền data_interval_end |
| ingested_at / captured_at | timestamptz | Thời điểm nhận ticker response; mọi hàng trong batch dùng cùng giá trị |
| window_open_timestamp | timestamptz | openTime của cửa sổ ticker |
| snapshot_timestamp | timestamptz | closeTime của ticker, giữ mili giây |
| published_at | timestamptz | Thời điểm release GA được publish |
| token_key | text | MD5(symbol), khóa dimension cặp |
| metric_key | text | MD5 biểu diễn có phân cách/độ dài của symbol và batch ID |

Timestamp lưu có timezone; Streamlit hiển thị theo UTC. Không bỏ timezone trong tầng warehouse.

## Bronze

`raw_crypto_tickers`: symbol + batch_id là primary key. `raw_payload` là JSON ticker nguyên bản; `metadata_payload` là exchangeInfo.symbols entry của cùng symbol, hoặc {} khi không có. `ingestion_batches.ticker_count` là số ticker API trả về; manifest commit cùng raw rows.

| Bảng / cột | Ý nghĩa |
|---|---|
| raw_crypto_tickers.symbol | Cặp giao dịch (một phần PK) |
| raw_crypto_tickers.batch_id | Batch chứa bản ghi (một phần PK) |
| raw_crypto_tickers.raw_payload | JSONB ticker 24h nguyên bản từ API |
| raw_crypto_tickers.metadata_payload | JSONB exchangeInfo entry, `{}` nếu thiếu |
| raw_crypto_tickers.batch_timestamp | Nhãn lịch chạy của batch |
| raw_crypto_tickers.ingested_at | Thời điểm thu thập, dùng chung cả batch |
| ingestion_batches.batch_id | PK; Airflow run_id hoặc batch thủ công |
| ingestion_batches.batch_timestamp | Nhãn lịch chạy |
| ingestion_batches.captured_at | Thời điểm thu thập; cột freshness của dbt source |
| ingestion_batches.ticker_count | Số ticker API trả về (> 0) |

## Silver / Gold fact

| Cột | Đơn vị / ý nghĩa |
|---|---|
| base_asset / quote_asset | Mã asset từ exchangeInfo; thiếu thì NULL |
| trading_status | Status tại lúc lấy metadata; UNKNOWN nếu thiếu |
| is_spot_trading_allowed | Quyền spot tại lúc lấy metadata |
| current_price | Giá gần nhất, quote / một đơn vị base |
| open_price_24h | Giá đầu cửa sổ rolling 24h; không phải giá mở cửa ngày UTC |
| price_change_24h | Chênh lệch giá, đơn vị quote / base |
| price_change_percent_24h | Điểm phần trăm: 5 nghĩa là 5%, không phải 500% |
| high_price_24h / low_price_24h | Giá cao/thấp trong cửa sổ rolling, quote / base |
| volume_base_24h | Số đơn vị base giao dịch trong cửa sổ |
| volume_quote_24h | Số đơn vị quote giao dịch trong cửa sổ |
| trade_count_24h | Số giao dịch trong cửa sổ |
| is_analytics_eligible | Cặp được đưa vào GA latest/history hay không |
| exclusion_reason | missing_metadata / inactive / nonpositive_price / no_activity; NULL nếu đủ điều kiện |

Các số đo giá/volume dùng numeric để giữ độ chính xác SQL. Streamlit chuyển đổi số liệu cho mục đích hiển thị; dữ liệu dashboard không dùng cho đối soát kế toán.

## Gold dimension

`dim_tokens` một hàng mỗi symbol. Ưu tiên metadata đã biết mới nhất, tránh một lần thiếu metadata xóa thông tin asset cũ. `latest_trading_status` là status từ hàng được chọn, không phải SCD2; fact vẫn giữ status từng snapshot.

## GA

| Bảng / cột | Ý nghĩa |
|---|---|
| latest_tickers | Chỉ batch được chỉ định, không lấy latest riêng từng symbol |
| gain_rank / loss_rank | Dense rank theo % change trong từng quote; đồng hạng có thể làm top 10 có > 10 hàng |
| volume_rank | Row number theo volume giảm dần, symbol là tie-break |
| market_overview.returned_pairs | Số raw/typed rows trong nhóm batch + quote |
| active_pairs | Số cặp đủ điều kiện phân tích; không bằng số coin duy nhất |
| excluded_pairs | returned_pairs - active_pairs |
| advancing_pairs / declining_pairs | Số cặp đủ điều kiện có % change > 0 / < 0 |
| avg_change_percent_24h | Trung bình không trọng số trên các cặp đủ điều kiện |
| volume_quote_24h | Tổng rolling quote volume trong một quote và một batch |
| symbol_history | Các snapshot đủ điều kiện tới thời điểm capture của batch publish |
| publication_status | Một hàng định danh release GA hiện tại |

Volume không additive theo thời gian vì cửa sổ chồng lấn. Không cộng khác quote. Không có market cap, USD normalization, calendar OHLC hoặc exact hourly traded volume trong nguồn hiện tại.

## Nguồn gốc dữ liệu (lineage)

![Data lineage: bảng, grain, khóa và cổng kiểm soát từ Binance Spot API đến Streamlit](assets/data-lineage.png)

Luồng lineage đầy đủ: `Binance /ticker/24hr` + `/exchangeInfo` → `bronze.raw_crypto_tickers` / `ingestion_batches` → `silver.stg_crypto_tickers` → `gold.dim_tokens` + `gold.fact_market_metrics` → `ga_candidate.{latest_tickers,market_overview,symbol_history}` → (dbt build & test pass) → `ga.{latest_tickers,market_overview,symbol_history,publication_status}` → `dashboard/app.py`. Sơ đồ gốc: [`docs/assets/data-lineage.svg`](assets/data-lineage.svg); tạo lại bằng `python scripts/draw_architecture.py`.

### ga_candidate (schema kỹ thuật của dbt)

`ga_candidate` cùng cấu trúc với `ga` nhưng chỉ là kết quả build/test trước khi publish; nó **không** dành cho reader. `scripts/publish_ga.py` kiểm tra manifest batch, ba mart cùng `batch_id`, rồi `DELETE + INSERT` nội dung `ga` trong một transaction.

| Bảng | Grain | Nguồn |
|---|---|---|
| ga_candidate.latest_tickers | symbol (theo batch chỉ định) | `fact_market_metrics` |
| ga_candidate.market_overview | batch_id + quote_asset | `fact_market_metrics` |
| ga_candidate.symbol_history | symbol + batch_id | `fact_market_metrics` (`ingested_at <= captured_at`) |

Volume không additive theo thời gian vì cửa sổ chồng lấn. Không cộng khác quote. Không có market cap, USD normalization, calendar OHLC hoặc exact hourly traded volume trong nguồn hiện tại. Evidence lịch sử (định dạng sinh khác stack hiện tại) nằm trong `docs/evidence/`.

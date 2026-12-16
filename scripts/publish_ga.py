"""Publish tested GA candidates transactionally; failure preserves the previous release.

Preflight guards (all inside the publish transaction, before any GA row changes):
- the batch must be committed in the Bronze manifest;
- publishing a batch older than the current GA release is refused unless the
  caller explicitly passes ``allow_rollback``;
- all three candidate marts must describe the same batch: ``latest_tickers``
  holds only that batch, ``market_overview`` contains that batch with an
  ``active_pairs`` total matching the latest row count, and ``symbol_history``
  contains the same number of rows for that batch; neither history mart may
  contain data captured after the batch;
- an existing GA table whose columns (name, type, order) differ from the
  candidate is a schema-drift error, never a silent positional copy. Rows are
  copied with an explicit column list.
"""
import argparse

from psycopg2 import sql

from ingest_market_data import warehouse_connection
from pipeline_logging import configure_logging, get_context_logger

MARTS = ("market_overview", "latest_tickers", "symbol_history")


def _columns(cur, schema, table):
    cur.execute(
        """
        SELECT a.attname, format_type(a.atttypid, a.atttypmod)
        FROM pg_attribute a
        JOIN pg_class c ON c.oid = a.attrelid
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = %s AND c.relname = %s
          AND a.attnum > 0 AND NOT a.attisdropped
        ORDER BY a.attnum
        """,
        (schema, table),
    )
    return cur.fetchall()


def _check_candidate(cur, batch_id, captured_at):
    cur.execute("SELECT count(*), count(DISTINCT batch_id), min(batch_id) FROM ga_candidate.latest_tickers")
    latest_count, distinct_batches, only_batch = cur.fetchone()
    if latest_count == 0 or distinct_batches != 1 or only_batch != batch_id:
        raise ValueError("Candidate latest_tickers is empty or belongs to a different batch")

    cur.execute(
        """
        SELECT count(*) FILTER (WHERE batch_id = %s),
               coalesce(sum(active_pairs) FILTER (WHERE batch_id = %s), 0),
               max(captured_at)
        FROM ga_candidate.market_overview
        """,
        (batch_id, batch_id),
    )
    overview_rows, overview_active, overview_max_captured = cur.fetchone()
    if overview_rows == 0:
        raise ValueError("Candidate market_overview has no rows for this batch")
    if overview_active != latest_count:
        raise ValueError(
            f"Candidate market_overview active_pairs ({overview_active}) "
            f"does not match latest_tickers rows ({latest_count})"
        )
    if overview_max_captured is not None and overview_max_captured > captured_at:
        raise ValueError("Candidate market_overview contains data captured after this batch")

    cur.execute(
        """
        SELECT count(*) FILTER (WHERE batch_id = %s), max(ingested_at)
        FROM ga_candidate.symbol_history
        """,
        (batch_id,),
    )
    history_rows, history_max_ingested = cur.fetchone()
    if history_rows != latest_count:
        raise ValueError(
            f"Candidate symbol_history rows for this batch ({history_rows}) "
            f"do not match latest_tickers rows ({latest_count})"
        )
    if history_max_ingested is not None and history_max_ingested > captured_at:
        raise ValueError("Candidate symbol_history contains data captured after this batch")


def publish(batch_id, allow_rollback=False):
    conn = warehouse_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute("SELECT pg_advisory_xact_lock(8172402)")
                cur.execute("SELECT captured_at FROM bronze.ingestion_batches WHERE batch_id = %s", (batch_id,))
                batch = cur.fetchone()
                if not batch:
                    raise ValueError(f"Uncommitted batch: {batch_id}")
                captured_at = batch[0]

                cur.execute("SELECT batch_id, captured_at FROM ga.publication_status")
                current = cur.fetchone()
                if current and captured_at < current[1] and not allow_rollback:
                    raise ValueError(
                        f"Refusing to publish older batch {batch_id} over current release "
                        f"{current[0]}; pass --allow-rollback for an intentional rollback"
                    )

                _check_candidate(cur, batch_id, captured_at)

                for name in MARTS:
                    target = sql.Identifier("ga", name)
                    source = sql.Identifier("ga_candidate", name)
                    candidate_columns = _columns(cur, "ga_candidate", name)
                    if not candidate_columns:
                        raise ValueError(f"Candidate table ga_candidate.{name} does not exist")
                    existing_columns = _columns(cur, "ga", name)
                    if existing_columns and existing_columns != candidate_columns:
                        raise ValueError(
                            f"Schema drift on ga.{name}: existing columns {existing_columns} "
                            f"differ from candidate {candidate_columns}; migrate GA explicitly"
                        )
                    cur.execute(sql.SQL("CREATE TABLE IF NOT EXISTS {} (LIKE {} INCLUDING ALL)").format(target, source))
                    column_list = sql.SQL(", ").join(sql.Identifier(col) for col, _ in candidate_columns)
                    # DELETE preserves old MVCC snapshots for concurrent BI readers.
                    cur.execute(sql.SQL("DELETE FROM {}").format(target))
                    cur.execute(
                        sql.SQL("INSERT INTO {} ({}) SELECT {} FROM {}").format(
                            target, column_list, column_list, source
                        )
                    )
                cur.execute("""
                    INSERT INTO ga.publication_status(singleton, batch_id, captured_at)
                    VALUES (TRUE, %s, %s)
                    ON CONFLICT(singleton) DO UPDATE SET batch_id = EXCLUDED.batch_id,
                      captured_at = EXCLUDED.captured_at, published_at = CURRENT_TIMESTAMP
                """, (batch_id, captured_at))
        get_context_logger(
            __name__, batch_id=batch_id, stage="publish", status="SUCCEEDED", mart_count=len(MARTS)
        ).info("ga_published")
    except Exception as exc:
        get_context_logger(
            __name__,
            batch_id=batch_id,
            stage="publish",
            status="FAILED",
            error_type=type(exc).__name__,
        ).exception("publication_failed")
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    configure_logging()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch-id", required=True)
    parser.add_argument(
        "--allow-rollback",
        action="store_true",
        help="intentionally publish a batch older than the current GA release",
    )
    args = parser.parse_args()
    publish(args.batch_id, allow_rollback=args.allow_rollback)

"""Publish tested GA candidates transactionally; failure preserves the previous release."""
import argparse

from psycopg2 import sql

from ingest_market_data import warehouse_connection
from pipeline_logging import configure_logging, get_context_logger

MARTS = ("market_overview", "latest_tickers", "symbol_history")


def publish(batch_id):
    conn = warehouse_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute("SELECT pg_advisory_xact_lock(8172402)")
                cur.execute("SELECT captured_at FROM bronze.ingestion_batches WHERE batch_id = %s", (batch_id,))
                batch = cur.fetchone()
                if not batch:
                    raise ValueError(f"Uncommitted batch: {batch_id}")
                cur.execute("SELECT DISTINCT batch_id FROM ga_candidate.latest_tickers")
                if cur.fetchall() != [(batch_id,)]:
                    raise ValueError("Candidate is empty or belongs to a different batch")
                for name in MARTS:
                    target = sql.Identifier("ga", name)
                    source = sql.Identifier("ga_candidate", name)
                    cur.execute(sql.SQL("CREATE TABLE IF NOT EXISTS {} (LIKE {} INCLUDING ALL)").format(target, source))
                    # DELETE preserves old MVCC snapshots for concurrent BI readers.
                    cur.execute(sql.SQL("DELETE FROM {}").format(target))
                    cur.execute(sql.SQL("INSERT INTO {} SELECT * FROM {}").format(target, source))
                cur.execute("""
                    INSERT INTO ga.publication_status(singleton, batch_id, captured_at)
                    VALUES (TRUE, %s, %s)
                    ON CONFLICT(singleton) DO UPDATE SET batch_id = EXCLUDED.batch_id,
                      captured_at = EXCLUDED.captured_at, published_at = CURRENT_TIMESTAMP
                """, (batch_id, batch[0]))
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
    publish(parser.parse_args().batch_id)

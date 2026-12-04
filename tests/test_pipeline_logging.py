import io
import json
import logging
import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from pipeline_logging import configure_logging, get_context_logger


class PipelineLoggingTests(unittest.TestCase):
    def tearDown(self):
        root = logging.getLogger()
        for handler in list(root.handlers):
            if getattr(handler, "_pipeline_handler", False):
                root.removeHandler(handler)
                handler.close()

    def test_json_record_contains_standard_fields_and_context(self):
        stream = io.StringIO()
        configure_logging(stream=stream)

        logger = get_context_logger(
            "test_pipeline",
            batch_id="fixture__logging",
            stage="extract",
        )
        logger.info("snapshot_captured")

        record = json.loads(stream.getvalue())
        self.assertEqual(record["level"], "INFO")
        self.assertEqual(record["event"], "snapshot_captured")
        self.assertEqual(record["batch_id"], "fixture__logging")
        self.assertEqual(record["stage"], "extract")
        self.assertIn("timestamp", record)

    def test_repeated_configuration_does_not_duplicate_handlers(self):
        stream = io.StringIO()
        configure_logging(stream=stream)
        configure_logging(stream=stream)

        logger = get_context_logger("test_pipeline", stage="extract")
        logger.info("one_event")

        handlers = [
            handler
            for handler in logging.getLogger().handlers
            if getattr(handler, "_pipeline_handler", False)
        ]
        self.assertEqual(len(handlers), 1)
        self.assertEqual(len(stream.getvalue().splitlines()), 1)

    def test_sensitive_context_is_not_emitted(self):
        stream = io.StringIO()
        configure_logging(stream=stream)

        logger = get_context_logger(
            "test_pipeline",
            password="super-secret",
            secret="another-secret",
            token="bearer-token",
        )
        logger.warning("safe_event")

        output = stream.getvalue()
        self.assertNotIn("super-secret", output)
        self.assertNotIn("another-secret", output)
        self.assertNotIn("bearer-token", output)


if __name__ == "__main__":
    unittest.main()

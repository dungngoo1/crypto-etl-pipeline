import ast
from pathlib import Path
import unittest


DAG_PATH = Path(__file__).resolve().parents[1] / "dags" / "crypto_elt_pipeline.py"
DAG_SOURCE = DAG_PATH.read_text(encoding="utf-8")
DAG_TREE = ast.parse(DAG_SOURCE)


class DagContractTests(unittest.TestCase):
    def _dag_call(self):
        return next(
            node
            for node in ast.walk(DAG_TREE)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "DAG"
        )

    def _default_args(self):
        dag_call = self._dag_call()
        default_args = next(
            keyword.value
            for keyword in dag_call.keywords
            if keyword.arg == "default_args"
        )
        return {
            key.value: value
            for key, value in zip(default_args.keys, default_args.values)
        }

    def test_dag_enables_bounded_exponential_backoff(self):
        defaults = self._default_args()
        self.assertEqual(ast.literal_eval(defaults["retries"]), 2)
        self.assertIn("retry_delay", defaults)
        self.assertIn("retry_exponential_backoff", defaults)
        self.assertIs(ast.literal_eval(defaults["retry_exponential_backoff"]), True)
        self.assertEqual(
            ast.unparse(defaults["max_retry_delay"]),
            "timedelta(minutes=15)",
        )

    def test_dag_preserves_run_id_and_task_order(self):
        for task_id in (
            "extract_and_load_bronze",
            "source_freshness",
            "build_and_test_medallion",
            "publish_ga",
        ):
            self.assertIn(f'task_id="{task_id}"', DAG_SOURCE)
        self.assertIn('"{{ run_id }}"', DAG_SOURCE)
        self.assertIn("ingest >> freshness >> build >> publish", DAG_SOURCE)

    def test_dbt_build_uses_per_run_target_path(self):
        self.assertIn("--target-path", DAG_SOURCE)
        self.assertIn("/opt/airflow/logs/dbt/", DAG_SOURCE)
        self.assertIn("--log-path", DAG_SOURCE)
        # DBT_TARGET is dbt's reserved profile-target env var, never a path.
        self.assertNotIn('"DBT_TARGET"', DAG_SOURCE)
        self.assertNotIn("$DBT_TARGET\"", DAG_SOURCE)
        self.assertIn("replace(':', '_')", DAG_SOURCE)
        self.assertIn("replace('+', '_')", DAG_SOURCE)


if __name__ == "__main__":
    unittest.main()

"""Multi-task batches, queue, templates, brief and registry health."""

import tempfile
import unittest
from pathlib import Path

from app.agents import AGENTS
from app.config import Settings
from app.multitask import (
    TEMPLATES,
    approve_batch,
    create_batch,
    daily_brief,
    export_backup,
    parse_tasks,
)
from app.storage import RunStore


def temp_settings():
    tmp = tempfile.mkdtemp()
    return Settings(database_path=Path(tmp) / "runs.db")


class RegistryTest(unittest.TestCase):
    def test_sixty_agents_with_all_fields(self):
        self.assertGreaterEqual(len(AGENTS), 66)
        for agent in AGENTS:
            for field in ("mission", "workflow", "guardrail", "skill_file"):
                self.assertTrue(agent[field], f"{agent['id']} missing {field}")

    def test_every_agent_has_a_skill_file(self):
        root = Path(__file__).resolve().parent.parent
        for agent in AGENTS:
            self.assertTrue((root / agent["skill_file"]).exists(), agent["id"])


class ParseTest(unittest.TestCase):
    def test_tags_clients_and_noise(self):
        tasks = parse_tasks(
            "# comment\n"
            "1. [high] Acme Clinic | Write a proposal for a booking website\n"
            "- Plan a week of social posts\n"
            "[low] Draft an invoice reminder\n"
            "\n"
        )
        self.assertEqual(len(tasks), 3)
        self.assertEqual(tasks[0]["priority"], "high")
        self.assertEqual(tasks[0]["client"], "Acme Clinic")
        self.assertNotIn("[high]", tasks[0]["task"])
        self.assertEqual(tasks[2]["priority"], "low")


class BatchTest(unittest.TestCase):
    def test_plan_all_then_approve_all_offline(self):
        settings = temp_settings()
        tasks = parse_tasks(
            "[high] Write a proposal document for a clinic client\n"
            "Plan a week of social media posts for our studio\n"
            "Draft WhatsApp support replies for booking questions"
        )
        batch = create_batch(tasks, settings=settings)
        self.assertEqual(batch["count"], 3)
        self.assertTrue(all(p["run_id"] for p in batch["plans"]))
        self.assertTrue(all(p["tokens_used"] == 0 for p in batch["plans"]))
        # high priority planned first
        self.assertEqual(batch["plans"][0]["priority"], "high")

        store = RunStore(settings.database_path)
        ids = store.pending_ids(batch["batch_id"])
        self.assertEqual(len(ids), 3)
        outcome = approve_batch(ids, settings=settings)
        self.assertEqual(len(outcome["completed"]), 3)
        self.assertEqual(outcome["failed"], [])
        self.assertIn("Multi-task report", outcome["report"])
        self.assertEqual(store.pending_ids(batch["batch_id"]), [])
        queue = store.queue()
        self.assertTrue(all(r["batch_id"] == batch["batch_id"] for r in queue))

    def test_brief_templates_and_export(self):
        settings = temp_settings()
        self.assertGreaterEqual(len(TEMPLATES), 12)
        brief = daily_brief(settings)
        self.assertIn("Daily brief", brief)
        backup = export_backup(settings)
        self.assertIn("Agent Agency", backup)
        self.assertNotIn("API_KEY", backup)


if __name__ == "__main__":
    unittest.main()

# Copyright (c) Microsoft Corporation. All rights reserved.
# Licensed under the MIT License.

import json
import unittest
from pathlib import Path

from src.message_features import format_feedback_submission


class CatalogMetadataTests(unittest.TestCase):
    def test_agent_terminology(self):
        catalog_path = Path(__file__).resolve().parents[1] / "assets" / "sample.json"
        with catalog_path.open(encoding="utf-8") as catalog_file:
            sample = json.load(catalog_file)[0]

        self.assertEqual(sample["title"], "Agent AI Messages Sample")
        self.assertIn("agent messages", sample["shortDescription"])
        self.assertIn("agent messages", sample["longDescription"][0])
        self.assertIn("AI agent message", sample["thumbnails"][0]["alt"])


class FeedbackFormattingTests(unittest.TestCase):
    def test_optional_feedback_and_reaction(self):
        self.assertEqual(
            format_feedback_submission({"actionValue": {}}),
            "Provided reaction: No reaction<br> Feedback: No feedback was provided.",
        )
        self.assertEqual(
            format_feedback_submission(
                {"actionValue": {"reaction": "like", "feedback": {"feedbackText": "Useful"}}}
            ),
            "Provided reaction: like<br> Feedback: Useful",
        )

    def test_invalid_feedback_payloads_raise(self):
        for value in (None, {}, {"actionValue": None}, {"actionValue": {"feedback": "[]"}}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                format_feedback_submission(value)
        with self.assertRaises(json.JSONDecodeError):
            format_feedback_submission({"actionValue": {"feedback": "{"}})

# Copyright (c) Microsoft Corporation. All rights reserved.
# Licensed under the MIT License.

"""Supplementary checks for task-module sample-specific behavior."""

from types import SimpleNamespace
import unittest
from unittest.mock import patch

from src.agent import report_error


class ErrorHandlerTests(unittest.TestCase):
    def test_error_handler_logs_error_and_activity_context(self):
        context = SimpleNamespace(activity=SimpleNamespace(type="invoke"))
        error = RuntimeError("dialog failed")

        with patch("builtins.print") as print_message:
            report_error(context, error)

        self.assertEqual(
            [call.args[0] for call in print_message.call_args_list],
            ["Agent error: dialog failed", "Activity: invoke"],
        )


if __name__ == "__main__":
    unittest.main()

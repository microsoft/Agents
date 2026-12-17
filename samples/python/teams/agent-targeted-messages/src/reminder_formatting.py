# Copyright (c) Microsoft Corporation. All rights reserved.
# Licensed under the MIT License.

"""Formatting shared by reminder lists and cards."""


def format_time_span(seconds: float) -> str:
    total = round(seconds)
    if total >= 3600:
        return f"{total // 3600}h {(total % 3600) // 60}m"
    if total >= 60:
        return f"{total // 60}m {total % 60}s"
    return f"{total}s"

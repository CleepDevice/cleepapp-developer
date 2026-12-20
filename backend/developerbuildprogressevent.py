#!/usr/bin/env python
# -*- coding: utf-8 -*-

from cleep.libs.internals.event import Event


class DeveloperBuildProgressEvent(Event):
    """
    developer.build.progress event
    """

    EVENT_NAME = "developer.build.progress"
    EVENT_PROPAGATE = False
    EVENT_PARAMS = [
        "step",
        "label",
        "percent",
        "done",
        "success",
        "cancelled",
        "error",
        "module",
        "package",
    ]

    def __init__(self, params):
        """
        Constructor

        Args:
            params (dict): event parameters
        """
        Event.__init__(self, params)

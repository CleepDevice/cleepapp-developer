#!/usr/bin/env python
# -*- coding: utf-8 -*-

from cleep.libs.internals.event import Event


class DeveloperCheckProgressEvent(Event):
    """
    developer.check.progress event
    """

    EVENT_NAME = "developer.check.progress"
    EVENT_PROPAGATE = False
    EVENT_PARAMS = ["step", "label", "index", "total", "percent"]

    def __init__(self, params):
        """
        Constructor

        Args:
            params (dict): event parameters
        """
        Event.__init__(self, params)

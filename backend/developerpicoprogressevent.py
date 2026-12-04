#!/usr/bin/env python
# -*- coding: utf-8 -*-

from cleep.libs.internals.event import Event


class DeveloperPicoProgressEvent(Event):
    """
    developer.pico.progress event
    """

    EVENT_NAME = "developer.pico.progress"
    EVENT_PROPAGATE = False
    EVENT_PARAMS = ["step", "label", "index", "total", "percent", "done"]

    def __init__(self, params):
        """
        Constructor

        Args:
            params (dict): event parameters
        """
        Event.__init__(self, params)

#!/usr/bin/env python
# -*- coding: utf-8 -*-

from cleep.libs.internals.event import Event


class DeveloperPublishRequestEvent(Event):
    """
    Fired when the developer asks CleepDesktop to start an app market publish flow.

    Propagated so Desktop can open confirm / interest dialogs.

    Params:
        module (str): application name
        version (str): application version (from last analyze / MODULE_VERSION)
    """

    EVENT_NAME = "developer.publish.request"
    EVENT_PROPAGATE = True
    EVENT_PARAMS = ["module", "version"]

    def __init__(self, params):
        """
        Constructor

        Args:
            params (dict): event parameters
        """
        Event.__init__(self, params)

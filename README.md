# Developer [![Coverage Status](https://coveralls.io/repos/github/CleepDevice/cleepapp-developer/badge.svg)](https://coveralls.io/github/CleepDevice/cleepapp-developer) [![Codacy Badge](https://app.codacy.com/project/badge/Grade/9f7643837f844164b846fd3970cb1633)](https://www.codacy.com/gh/CleepDevice/cleepapp-developer/dashboard?utm_source=github.com&amp;utm_medium=referral&amp;utm_content=CleepDevice/cleepapp-developer&amp;utm_campaign=Badge_Grade)

Developer application for Cleep

![](https://github.com/CleepDevice/cleepapp-developer/raw/master/resources/background.jpg)

## Presentation

This application allows you to develop as easily as possible new applications in Cleep environement.

It installs [cleep-cli](https://github.com/CleepDevice/cleep-cli) which is a dedicated cli that executes dedicated Cleep commands directly on device.

It allows to create new application, check your application code, execute unit tests...

Thanks to this cli and the developer application, you can develop remotely without connecting to the device.

## Features

### Developer helpers

* Create new application: it creates default application with default documentation config, base backend and frontend skeleton and default test file.
* Access to Cleep logs shortcut
* Gives links to best development practices: semver, changelog...

### Tests

This feature helps you running application unit tests displaying results. You can also view code coverage of latest run.

### Documentation

Documentation generation with output. It helps you fix warning or errors and preview generated documentation (in text format)

### Application build

It checks backend and frontend mandatory stuff and returns errors that need to be fixed and warnings. It also check version and changelog content.
The analyze report is displayed in developer page with all app informations helping you to check if your next release is ok for you.

Finally a build application button is available to create ready to publish archive. In the future, a publication button will be added to directly publish your application in Cleep market.

### Remote development

Preferred path: enable **Developer mode** in CleepDesktop (Preferences → Developer) and sync sources over SSH/rsync. On the device, developer disables static HTTP caching and `cleep-cli watch` syncs files, mints a fresh asset bust, then reloads the UI — so local edits never stick behind a browser cache.

You can also push from any editor/tool that can rsync/SFTP to the device, or develop directly on the device over SSH. See [cleep-cli watch usage](https://github.com/CleepDevice/cleep-cli#watch-usage) and [local developments](https://github.com/CleepDevice/cleep-cli#local-developments).

### Pico firmwares

Optional `firmwares/` packages (zip + `.manifest`) are validated by Analyze and included in the Build archive. After install/update on a device, CleepDesktop can flash them via **Flash Pico**. See the [Raspberry Pi Pico wiki page](https://github.com/CleepDevice/cleep/wiki/Raspberry-pi-Pico) (draft source: `docs/wiki-raspberry-pi-pico.md`).

## How it works

Open the developer config page from the app tile. Use the **Develop**, **Quality**, and **Release** tabs: create/select an app, run tests and docs checks, then Analyze and Build.

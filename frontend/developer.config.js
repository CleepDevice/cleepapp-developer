/**
 * Developer configuration component
 * Release / Tests / Documentation / Breaking / Firmware / Helpers / Guidelines
 */
angular
.module('Cleep')
.directive('developerConfigComponent', ['$rootScope', 'toastService', 'cleepService', 'developerService', 'systemService', '$sce', '$q', '$mdDialog', '$window', '$timeout',
function($rootScope, toast, cleepService, developerService, systemService, $sce, $q, $mdDialog, $window, $timeout) {

    var developerController = ['$scope', function($scope) {
        var self = this;
        self.developerService = developerService;
        self.config = {
            moduleInDev: null,
            picoSdkVersion: '',
        };
        self.selectedModule = null;
        self.modules = [];
        self.embeddedInDesktop = cleepService.isEmbeddedInDesktop();
        self.checkData = null;
        self.packageBuilt = false;
        self.packageStale = false;
        self.__configRpcDone = false;
        self.buildError = null;
        self.buildErrorNote = '';
        self.building = false;
        self.buildProgress = 0;
        self.buildProgressLabel = '';
        self.buildProgressStep = null;
        self.selectedTab = 'release';
        self.newApplicationName = '';
        self.loading = false;
        self.analyzing = false;
        self.analyzeProgress = 0;
        self.analyzeProgressLabel = '';
        self.analyzeError = null;
        self.wizard = null;
        self.wizardDepOptions = [];
        self.WIZARD_TABS = ['base', 'usage', 'infos', 'companion', 'build'];
        self.wizardCategories = [
            {
                id: 'APPLICATION',
                label: 'APPLICATION',
                icon: 'application-outline',
                description: 'Generic application with no specific purpose.',
            },
            {
                id: 'MOBILE',
                label: 'MOBILE',
                icon: 'bike',
                description: 'For use in a car, on a bike, or while hiking.',
            },
            {
                id: 'DRIVER',
                label: 'DRIVER',
                icon: 'chip',
                description: 'Provides a hardware driver only (HAT, USB, …).',
            },
            {
                id: 'HOMEAUTOMATION',
                label: 'HOMEAUTOMATION',
                icon: 'home-automation',
                description: 'Home automation (lights, heating, …).',
            },
            {
                id: 'MEDIA',
                label: 'MEDIA',
                icon: 'music',
                description: 'Music or video (e.g. a music player).',
            },
            {
                id: 'SERVICE',
                label: 'SERVICE',
                icon: 'cloud-outline',
                description: 'Connects to a service, often online (weather, tunnel, …).',
            },
            {
                id: 'HOBBY',
                label: 'HOBBY',
                icon: 'robot-outline',
                description: 'DIY projects (robotics, …).',
            },
        ];
        self.wizardCategoryOptions = self.wizardCategories.map(function(item) {
            return { value: item.id, label: item.label };
        });
        self.wizardBaseClasses = [
            {
                id: 'CleepModule',
                label: 'CleepModule',
                icon: 'puzzle-outline',
                description: 'Standard application: devices, config page, RPC commands. Default choice for most apps.',
            },
            {
                id: 'CleepResources',
                label: 'CleepResources',
                icon: 'memory',
                description: 'Application that shares exclusive peripherals (audio, capture, …) through CriticalResources.',
            },
            {
                id: 'CleepRenderer',
                label: 'CleepRenderer',
                icon: 'monitor-speaker',
                description: 'Renders bus profiles (display, audio, home automation). Implements on_render().',
            },
            {
                id: 'CleepExternalBus',
                label: 'CleepExternalBus',
                icon: 'transit-connection-variant',
                description: 'External bus / peer transport that advertises device identity and remote-access URLs.',
            },
            {
                id: 'CleepRemoteAccessModule',
                label: 'CleepRemoteAccessModule',
                icon: 'lan-connect',
                description: 'Publishes a public tunnel URL (ngrok-like) and optional Desktop LAN gateway.',
            },
        ];
        self.wizardBaseClassOptions = self.wizardBaseClasses.map(function(item) {
            return { value: item.id, label: item.label };
        });
        self.wizardFirmwareOptions = [
            { value: 'uf2', label: 'UF2 (C/C++)' },
            { value: 'micropython', label: 'MicroPython' },
        ];
        self.remoteDevUrl = '<a href="https://github.com/CleepDevice/cleep-cli#watch-usage" target="_blank">Cleep-cli watch usage</a>';
        self.mdiUrl = '<a href="https://pictogrammers.com/library/mdi/" target="_blank">material-design-icons.com</a>';
        self.semverUrl = '<a href="https://semver.org/" target="_blank">semver.org</a>';
        self.changelogUrl = '<a href="https://keepachangelog.com/" target="_blank">keepachangelog.com</a>';
        self.testUrl = '<a href="https://docs.pytest.org/" target="_blank">pytest docs</a>';
        self.descUrl = '<a href="https://github.com/CleepDevice/cleepapp-developer/wiki/desc.json" target="_blank">Wiki on desc.json</a>';
        self.docstringUrl = '<a href="https://sphinxcontrib-napoleon.readthedocs.io/en/latest/example_google.html" target="_blank">Google docstring</a>';
        self.PICO_WIKI_URL = 'https://github.com/CleepDevice/cleep/wiki/Raspberry-pi-Pico';
        self.picoWikiUrl = '<a href="' + self.PICO_WIKI_URL + '" target="_blank">Cleep wiki — Raspberry Pi Pico</a>';
        self.testsOutput = undefined;
        self.includeFunctionalTests = false;
        self.docsOutput = undefined;
        self.firmwareOutput = undefined;
        self.isDocsHtml = false;
        self.docsCheckError = null;
        self.breakingChanges = undefined;
        self.MIN_APPLICATION_NAME_LENGTH = 3;
        self.picoSdk = { installed: false };
        self.picoSdkSummary = '';
        self.picoDiskNote = null;
        // Single Firmware-tab banner (errors + warnings aggregated).
        self.picoFirmwareBanner = null;
        // Warn (orange) when free space is at or below this, even if still >= required.
        self.PICO_DISK_WARN_BYTES = 2.4 * 1024 * 1024 * 1024;
        self.picoSdkButtons = [];
        self.picoSdkBusy = false;
        self.picoSdkProgress = {
            step: null,
            label: '',
            index: 0,
            total: 0,
            percent: 0,
            done: false,
        };
        self.picoSdkProgressLabel = '';
        self.picoFirmwareStatus = null;
        self.picoFirmwareItems = [];
        self.picoFirmwareBusy = false;

        self.$onDestroy = function() {
            (self._unsubscribers || []).forEach(function(off) {
                if (typeof off === 'function') {
                    off();
                }
            });
            self._unsubscribers = [];
        };

        self.__modulesList = function(all) {
            if (all === undefined) {
                all = false;
            }

            const temp = [];
            for (const module in cleepService.modules) {
                if (!all) {
                    if (cleepService.modules[module].core === true || module === 'developer') {
                        continue;
                    }
                }
                temp.push(module);
            }
            return temp.sort();
        };

        self.godMode = function() {
            toast.info('God mode activated, all applications are available in list');
            const selected = self.selectedModule;
            self.modules = self.__modulesList(true);
            // Force md-select to drop stale selected marks after options grow
            self.selectedModule = undefined;
            $timeout(function() {
                self.selectedModule = selected || '';
            }, 0);
        };

        self.setConfig = function(config) {
            if (config) {
                self.config.moduleInDev = config.moduleindev;
                self.selectedModule = config.moduleindev || '';
                self.config.picoSdkVersion = config.picosdkversion || '';
                // Restore last known SDK snapshot so Install/Update buttons
                // are correct before any Refresh round-trip.
                self.__setPicoSdk(config.picosdk || null);
                // Unlock Download/Publish from either:
                // - session flag (leave→return; sticky on developerService)
                // - persisted lastbuild (Cleep restart / fresh RPC via reloadModuleConfig)
                var moduleName = config.moduleindev;
                var fromConfig = !!(
                    config.lastbuild
                    && config.lastbuild.package
                    && moduleName
                    && config.lastbuild.module === moduleName
                );
                // Backend lastbuild is the source of truth (zip exists + sources not newer).
                // Session flag only covers the short window before the first RPC.
                var fromSession = !!(
                    !self.__configRpcDone
                    && moduleName
                    && developerService.packageReady
                    && developerService.lastBuiltModule === moduleName
                );
                self.packageBuilt = fromConfig || fromSession;
                self.packageStale = !!(
                    moduleName
                    && config.lastbuild_stale
                    && !self.packageBuilt
                );
                if (fromConfig && !developerService.packageReady) {
                    developerService.markPackageReady(
                        moduleName,
                        config.lastbuild.package
                    );
                } else if (self.__configRpcDone && !fromConfig) {
                    developerService.clearPackageReady();
                }
                // Restore Analyze report so Build stays usable after leave→return
                // or a Desktop/Cleep reload (lastcheck is persisted in developer.conf).
                if (
                    moduleName
                    && config.lastcheck
                    && config.lastcheck.module === moduleName
                    && config.lastcheck.data
                ) {
                    self.checkData = self.__prepareCheckData(config.lastcheck.data);
                    developerService.markCheckData(moduleName, self.checkData);
                    self.analyzeError = null;
                } else if (
                    !self.__configRpcDone
                    && moduleName
                    && developerService.lastCheckModule === moduleName
                    && developerService.lastCheckData
                ) {
                    self.checkData = developerService.lastCheckData;
                    self.analyzeError = null;
                } else {
                    self.checkData = null;
                    if (self.__configRpcDone) {
                        developerService.clearCheckData();
                    }
                }
            }
        };

        self.__loadConfig = function() {
            if (self.__configLoadStarted) {
                return;
            }
            self.__configLoadStarted = true;
            // 1) Apply cached config immediately so leave→return can unlock from
            //    developerService.lastBuiltModule before the RPC returns.
            var cached = cleepService.modules && cleepService.modules.developer
                && cleepService.modules.developer.config;
            if (cached) {
                self.setConfig(cached);
            }
            self.modules = self.__modulesList(false);
            if (self.config.moduleInDev && self.modules.indexOf(self.config.moduleInDev) === -1) {
                self.modules = self.__modulesList(true);
            }
            // 2) Fresh RPC — boot cache misses lastbuild written after a build.
            return cleepService.reloadModuleConfig('developer')
                .then(function(config) {
                    self.__configRpcDone = true;
                    self.setConfig(config);
                    self.modules = self.__modulesList(false);
                    if (self.config.moduleInDev && self.modules.indexOf(self.config.moduleInDev) === -1) {
                        self.modules = self.__modulesList(true);
                    }
                    return config;
                });
        };

        self.__refreshReleaseState = function() {
            self.__configLoadStarted = false;
            self.__configRpcDone = false;
            return self.__loadConfig();
        };

        self.$onInit = function() {
            // Runs after the whole controller body, so helpers like __setPicoSdk exist.
            self.__loadConfig();
        };

        self.requireSelectedApp = function() {
            if (!self.config.moduleInDev) {
                toast.error('Please select an application');
                return false;
            }
            return true;
        };

        self.selectModule = function() {
            developerService.selectApplicationForDevelopment(self.selectedModule)
                .then(function() {
                    return cleepService.reloadModuleConfig('developer');
                })
                .then(function(config) {
                    self.__configRpcDone = true;
                    self.setConfig(config);
                    // setConfig restores checkData only when lastcheck matches
                    if (
                        !config.moduleindev
                        || !config.lastcheck
                        || config.lastcheck.module !== config.moduleindev
                    ) {
                        self.checkData = null;
                        developerService.clearCheckData();
                    }
                    self.analyzeError = null;
                    self.__setBuildError(null);
                    // packageBuilt comes from config.lastbuild via setConfig
                    self.building = false;
                    self.buildProgress = 0;
                    self.buildProgressLabel = '';
                    self.buildProgressStep = null;
                    // Drop previous app's firmware rows; Refresh reloads for the new one.
                    self.__applyPicoFirmwareStatus(null);
                    if (config.moduleindev) {
                        toast.success('App "' + self.selectedModule + '" selected for development');
                    } else {
                        toast.success('Development disabled');
                    }
                });
        };

        self.__sectionList = function(section) {
            if (!section || !Array.isArray(section)) {
                return [];
            }
            return section;
        };

        /** Flatten CLI error/warning items (string or {code,msg}) for config-list. */
        self.__displayItems = function(section) {
            return self.__sectionList(section).map(function(item) {
                if (item == null) {
                    return '';
                }
                if (typeof item === 'string' || typeof item === 'number') {
                    return String(item);
                }
                if (item.title) {
                    return item;
                }
                if (item.msg) {
                    return item.code ? (item.code + ': ' + item.msg) : String(item.msg);
                }
                return String(item);
            });
        };

        self.__errorsCount = function(data) {
            return self.__sectionList(data.backend && data.backend.errors).length
                + self.__sectionList(data.frontend && data.frontend.errors).length
                + self.__sectionList(data.tests && data.tests.errors).length
                + self.__sectionList(data.scripts && data.scripts.errors).length
                + self.__sectionList(data.changelog && data.changelog.errors).length
                + self.__sectionList(data.breaking_changes && data.breaking_changes.errors).length
                + self.__sectionList(data.pragma && data.pragma.errors).length
                + self.__sectionList(data.filesystem && data.filesystem.errors).length
                + self.__sectionList(data.firmwares && data.firmwares.errors).length;
        };

        self.__warningsCount = function(data) {
            return self.__sectionList(data.backend && data.backend.warnings).length
                + self.__sectionList(data.frontend && data.frontend.warnings).length
                + self.__sectionList(data.tests && data.tests.warnings).length
                + self.__sectionList(data.scripts && data.scripts.warnings).length
                + self.__sectionList(data.changelog && data.changelog.warnings).length
                + self.__sectionList(data.breaking_changes && data.breaking_changes.warnings).length
                + self.__sectionList(data.pragma && data.pragma.warnings).length
                + self.__sectionList(data.filesystem && data.filesystem.warnings).length
                + self.__sectionList(data.firmwares && data.firmwares.warnings).length;
        };

        self.analyzeSummaryType = function() {
            if (!self.checkData) {
                return 'note';
            }
            if (self.checkData.errorsCount > 0) {
                return 'error';
            }
            if (self.checkData.warningsCount > 0) {
                return 'warning';
            }
            return 'success';
        };

        self.analyzeSummaryIcon = function() {
            if (!self.checkData) {
                return 'information';
            }
            if (self.checkData.errorsCount > 0) {
                return 'alert-circle';
            }
            if (self.checkData.warningsCount > 0) {
                return 'alert';
            }
            return 'check-circle';
        };

        self.analyzeSummaryNote = function() {
            if (!self.checkData) {
                return '';
            }
            const errors = self.checkData.errorsCount;
            const warnings = self.checkData.warningsCount;
            if (errors > 0) {
                return '<b>Analysis failed:</b> '
                    + errors + ' error' + (errors === 1 ? '' : 's')
                    + (warnings ? (', ' + warnings + ' warning' + (warnings === 1 ? '' : 's')) : '')
                    + '. See the sections below for where to fix them.';
            }
            if (warnings > 0) {
                return '<b>Analysis passed with warnings:</b> '
                    + warnings + ' warning' + (warnings === 1 ? '' : 's')
                    + '. Review the sections below before building.';
            }
            return '<b>Analysis passed:</b> no errors or warnings.';
        };

        /** Release summary row: "N firmware(s) found". */
        self.firmwaresFoundLabel = function() {
            if (!self.checkData || !self.checkData.firmwares) {
                return '—';
            }
            const n = self.checkData.firmwares.count || 0;
            return n + ' firmware' + (n === 1 ? '' : 's') + ' found';
        };

        /** Ensure Unreleased / version mismatch always appear as Changelog errors. */
        self.__ensureChangelogVersionErrors = function(data) {
            const changelog = data.changelog || {};
            const backendVersion = (data.backend && data.backend.metadata
                && data.backend.metadata.version) || null;
            const changelogVersion = changelog.version || null;
            const errors = Array.isArray(changelog.errors) ? changelog.errors.slice() : [];
            const pushUnique = function(message) {
                if (errors.indexOf(message) === -1) {
                    errors.push(message);
                }
            };

            if (changelog.unreleased) {
                pushUnique(
                    'Changelog top section is still Unreleased — publish a versioned '
                    + 'entry before build'
                );
            }
            if (!changelogVersion) {
                pushUnique(
                    'Could not read a version from the changelog top section '
                    + '(expected keep-a-changelog ## [x.y.z])'
                );
            } else if (!backendVersion) {
                pushUnique('Could not read MODULE_VERSION from the backend check');
            } else if (changelogVersion !== backendVersion) {
                pushUnique(
                    'Changelog version "' + changelogVersion
                    + '" does not match MODULE_VERSION "' + backendVersion + '"'
                );
            }

            changelog.errors = errors;
            data.changelog = changelog;
        };

        self.isBuildBlocked = function() {
            if (!self.checkData) {
                return true;
            }
            return self.checkData.errorsCount > 0
                || !self.checkData.versionOk
                || !self.checkData.uf2Ready;
        };

        self.buildBlockedNote = function() {
            if (!self.checkData) {
                return '';
            }
            if (self.checkData.errorsCount > 0 || !self.checkData.versionOk) {
                return 'Build stays disabled while analysis errors remain. '
                    + 'Fix the issues listed above, then run Analyze again.';
            }
            if (!self.checkData.uf2Ready) {
                return 'Build stays disabled until UF2 firmwares are built '
                    + '(Firmware tab). '
                    + (self.checkData.uf2BlockingText || '');
            }
            return '';
        };

        /**
         * Normalize a raw check_application payload for the Release UI.
         * Deep-copied so persisted lastcheck is not mutated in place.
         */
        self.__prepareCheckData = function(raw) {
            const data = angular.copy(raw) || {};
            data.backend = data.backend || { errors: [], warnings: [], metadata: { urls: {} } };
            data.frontend = data.frontend || { errors: [], warnings: [] };
            data.scripts = data.scripts || { errors: [], warnings: [] };
            data.tests = data.tests || { errors: [], warnings: [] };
            data.changelog = data.changelog || { errors: [], warnings: [] };
            data.breaking_changes = data.breaking_changes || { errors: [], warnings: [] };
            data.pragma = data.pragma || { errors: [], warnings: [] };
            data.filesystem = data.filesystem || { errors: [], warnings: [] };
            data.firmwares = data.firmwares || { errors: [], warnings: [], count: 0 };

            data.backend.errors = self.__displayItems(data.backend.errors);
            data.backend.warnings = self.__displayItems(data.backend.warnings);
            data.frontend.errors = self.__displayItems(data.frontend.errors);
            data.frontend.warnings = self.__displayItems(data.frontend.warnings);
            data.scripts.errors = self.__displayItems(data.scripts.errors);
            data.scripts.warnings = self.__displayItems(data.scripts.warnings);
            data.tests.errors = self.__displayItems(data.tests.errors);
            data.tests.warnings = self.__displayItems(data.tests.warnings);
            data.changelog.errors = self.__displayItems(data.changelog.errors);
            data.changelog.warnings = self.__displayItems(data.changelog.warnings);
            data.breaking_changes.errors = self.__displayItems(data.breaking_changes.errors);
            data.breaking_changes.warnings = self.__displayItems(data.breaking_changes.warnings);
            data.pragma.errors = self.__displayItems(data.pragma.errors);
            data.pragma.warnings = self.__displayItems(data.pragma.warnings);
            data.filesystem.errors = self.__displayItems(data.filesystem.errors);
            data.filesystem.warnings = self.__displayItems(data.filesystem.warnings);
            data.firmwares.errors = self.__displayItems(data.firmwares.errors);
            data.firmwares.warnings = self.__displayItems(data.firmwares.warnings);

            data.backend.metadata = data.backend.metadata || {};
            data.backend.metadata.urls = data.backend.metadata.urls || {};
            if (data.backend.metadata.longdescription) {
                data.backend.metadata.longdescription = $sce.trustAsHtml(
                    data.backend.metadata.longdescription
                );
            }
            data.backend.metadata.urls.site = self.__buildHref(data.backend.metadata.urls.site);
            data.backend.metadata.urls.info = self.__buildHref(data.backend.metadata.urls.info);
            data.backend.metadata.urls.help = self.__buildHref(data.backend.metadata.urls.help);
            data.backend.metadata.urls.bugs = self.__buildHref(data.backend.metadata.urls.bugs);

            self.__ensureChangelogVersionErrors(data);
            data.errorsCount = self.__errorsCount(data);
            data.warningsCount = self.__warningsCount(data);
            data.versionOk = !data.changelog.unreleased
                && !!data.changelog.version
                && data.changelog.version === data.backend.metadata.version;
            data.uf2Ready = !(data.firmwares && data.firmwares.uf2_ready === false);
            data.uf2BlockingText = (data.firmwares && data.firmwares.uf2_blocking
                && data.firmwares.uf2_blocking.length)
                ? data.firmwares.uf2_blocking.join(' · ')
                : '';
            return data;
        };

        self.analyzeApplication = function() {
            if (!self.requireSelectedApp()) {
                return;
            }

            self.loading = true;
            self.analyzing = true;
            self.analyzeProgress = 0;
            self.analyzeProgressLabel = 'Starting analysis…';
            self.analyzeError = null;
            self.__setBuildError(null);
            self.checkData = null;
            self.packageBuilt = false;
            developerService.clearCheckData();

            developerService.checkApplication(self.config.moduleInDev)
                .then(function(resp) {
                    const data = self.__prepareCheckData(resp.data || {});
                    self.checkData = data;
                    developerService.markCheckData(self.config.moduleInDev, data);
                    self.analyzeProgress = 100;
                    self.analyzeProgressLabel = 'Analysis complete';
                    self.selectedTab = 'release';
                }, function(error) {
                    self.analyzeError = error;
                    developerService.clearCheckData();
                })
                .finally(function() {
                    self.analyzing = false;
                    self.loading = false;
                });
        };

        self.__buildHref = function(url) {
            if (!url) {
                return null;
            }
            return '<a href="' + url + '" target="_blank">' + url + '</a>';
        };

        self.__setBuildError = function(message) {
            self.buildError = message || null;
            if (!message) {
                self.buildErrorNote = '';
                return;
            }
            // Escape before embedding in cl-note HTML attribute / ng-bind-html
            const escaped = String(message)
                .replace(/&/g, '&amp;')
                .replace(/</g, '&lt;')
                .replace(/>/g, '&gt;')
                .replace(/"/g, '&quot;');
            self.buildErrorNote = '<b>Build failed:</b><br>' + escaped;
        };

        self.buildApplication = function() {
            if (!self.checkData || !self.requireSelectedApp() || self.building) {
                return;
            }

            self.packageBuilt = false;
            self.__setBuildError(null);
            self.building = true;
            // Keep >0 and <100 so config-progress cancel stays enabled
            self.buildProgress = 5;
            self.buildProgressLabel = 'Starting build…';
            self.buildProgressStep = 'starting';
            developerService.buildApplication(self.config.moduleInDev)
                .then(angular.noop, function(error) {
                    self.building = false;
                    self.buildProgress = 0;
                    self.buildProgressStep = 'failed';
                    self.__setBuildError(error || 'Build failed. Check Cleep logs.');
                });
        };

        self.cancelBuild = function() {
            if (!self.building) {
                return;
            }
            developerService.cancelBuild()
                .then(angular.noop, function(error) {
                    toast.error(error || 'Unable to cancel build');
                });
        };

        self.downloadApplication = function() {
            if (!self.packageBuilt || !self.requireSelectedApp()) {
                return;
            }

            // rpcService.download opens a browser download window — no Promise.
            // Do not toggle loading (a .then on undefined left buttons stuck forever).
            // Cancelling the browser download is normal and must not show an error.
            var win = developerService.downloadApplication();
            if (!win) {
                toast.warning('Download blocked — allow popups for this device');
                return;
            }
            toast.info('Download started');
        };

        self.publishApplication = function() {
            if (!self.packageBuilt || !self.requireSelectedApp() || !self.embeddedInDesktop) {
                return;
            }

            var version = (self.checkData
                && self.checkData.backend
                && self.checkData.backend.metadata
                && self.checkData.backend.metadata.version) || '';
            self.loading = true;
            developerService.publishApplication(self.config.moduleInDev, version)
                .then(function() {
                    toast.info('Publish request sent to CleepDesktop');
                })
                .finally(function() {
                    self.loading = false;
                });
        };

        self.clearLogs = function() {
            self.loading = true;
            systemService.clearLogs()
                .then(function() {
                    toast.info('Log file is cleared');
                })
                .finally(function() {
                    self.loading = false;
                });
        };

        self.openComponentsPage = function() {
            $window.location.href = '#!/module/developer/components';
        };

        self.syncCoreSources = function() {
            self.loading = true;
            toast.loading('Syncing core sources from Cleep repository...');
            developerService.syncCoreSources()
                .then(function() {
                    toast.success('Core sources synced');
                })
                .catch(function() {
                    // rpcService already toasts the error message
                })
                .finally(function() {
                    self.loading = false;
                    toast.close();
                });
        };

        self.openPicoWiki = function() {
            $window.open(self.PICO_WIKI_URL, '_blank');
        };

        self.openFirmwareTab = function() {
            self.selectedTab = 'firmware';
            // Buttons already follow saved conf; quiet refresh keeps disk/version fresh.
            self.refreshPicoSdk({ quiet: true });
            if (self.config.moduleInDev) {
                self.refreshPicoFirmwareStatus();
            }
        };

        self.__formatBytes = function(num) {
            let value = Number(num) || 0;
            const units = ['B', 'KiB', 'MiB', 'GiB', 'TiB'];
            for (let i = 0; i < units.length; i++) {
                if (value < 1024 || i === units.length - 1) {
                    if (i === 0) {
                        return Math.round(value) + ' ' + units[i];
                    }
                    return value.toFixed(1) + ' ' + units[i];
                }
                value /= 1024;
            }
            return Math.round(Number(num) || 0) + ' B';
        };

        self.__syncPicoSdkButtons = function() {
            // Ready (SDK + apt tools) → Update/Uninstall; otherwise Install.
            const ready = !!(self.picoSdk && self.picoSdk.installed && self.picoSdk.toolchain_ok);
            const hasSdk = !!(self.picoSdk && self.picoSdk.installed);
            // Also lock while a UF2 build runs (do not Update mid-build).
            const busy = !!(self.picoSdkBusy || self.picoFirmwareBusy);
            const loading = !!self.loading;
            const diskBlocked = !!(self.picoSdk && self.picoSdk.disk_ok === false);
            self.picoSdkButtons = [
                {
                    label: 'Install',
                    icon: 'download',
                    tooltip: 'Install compilation tools (first run often 10+ minutes)',
                    disabled: loading || busy || ready || diskBlocked,
                    click: function() { self.installPicoSdk(); },
                },
                {
                    label: 'Update',
                    icon: 'update',
                    tooltip: 'Update compilation tools to the pinned version',
                    disabled: loading || busy || !hasSdk,
                    click: function() { self.updatePicoSdk(); },
                },
                {
                    label: 'Uninstall',
                    icon: 'delete',
                    tooltip: 'Remove SDK tree (keeps apt packages)',
                    disabled: loading || busy || !hasSdk,
                    click: function() { self.uninstallPicoSdk(); },
                },
            ];
        };
        self.__syncPicoSdkButtons();

        self.__syncPicoFirmwareBanner = function() {
            const errors = [];
            const warnings = [];

            if (!self.config.moduleInDev) {
                warnings.push('Select an application above to manage Pico firmwares.');
            }

            if (self.picoDiskNote) {
                if (self.picoDiskNote.type === 'error') {
                    errors.push(self.picoDiskNote.text);
                } else if (self.picoDiskNote.type === 'warning') {
                    warnings.push(self.picoDiskNote.text);
                }
            }

            const sdk = self.picoSdk || {};
            if (!sdk.installed) {
                warnings.push('Compilation tools are not installed.');
            } else if (!sdk.toolchain_ok) {
                warnings.push('Compilation tools incomplete (compiler packages missing).');
            }

            const items = self.picoFirmwareItems || [];
            let uf2Issue = false;
            items.forEach(function(fw) {
                if (fw.kind !== 'uf2') {
                    return;
                }
                if (fw.status === 'missing') {
                    uf2Issue = true;
                    warnings.push(fw.slug + ': UF2 not built.');
                } else if (fw.status === 'stale') {
                    uf2Issue = true;
                    warnings.push(fw.slug + ': build does not match sources.');
                }
            });
            if (uf2Issue) {
                warnings.push('Build UF2 firmwares before packaging on the Release tab.');
            }

            if (errors.length) {
                self.picoFirmwareBanner = {
                    type: 'error',
                    icon: 'alert-circle',
                    text: errors.concat(warnings).join(' · '),
                };
            } else if (warnings.length) {
                self.picoFirmwareBanner = {
                    type: 'warning',
                    icon: 'alert',
                    text: warnings.join(' · '),
                };
            } else {
                self.picoFirmwareBanner = null;
            }
        };

        self.__setPicoDiskNote = function(info) {
            self.picoDiskNote = null;
            if (!info || typeof info.disk_free_bytes !== 'number') {
                return;
            }
            const free = self.__formatBytes(info.disk_free_bytes);
            const need = typeof info.disk_required_bytes === 'number'
                ? self.__formatBytes(info.disk_required_bytes)
                : null;
            if (info.disk_ok === false) {
                self.picoDiskNote = {
                    type: 'error',
                    text: need
                        ? ('Not enough free disk space: ' + free + ' free, need ' + need + '.')
                        : ('Not enough free disk space: ' + free + ' free.'),
                };
                return;
            }
            if (info.disk_free_bytes <= self.PICO_DISK_WARN_BYTES) {
                self.picoDiskNote = {
                    type: 'warning',
                    text: need
                        ? ('Disk space getting low: ' + free + ' free (install needs about ' + need + ').')
                        : ('Disk space getting low: ' + free + ' free.'),
                };
            }
        };

        self.__setPicoSdk = function(info) {
            const sdkOk = !!(info && info.installed);
            const toolsOk = !!(info && info.toolchain_ok);
            self.picoSdk = info || { installed: false, toolchain_ok: false };
            self.__setPicoDiskNote(info || null);

            if (!sdkOk) {
                self.picoSdkSummary = 'not installed';
            } else {
                const meta = [
                    info.version ? ('version ' + info.version) : null,
                    info.updated_at ? ('updated ' + info.updated_at) : null,
                ].filter(Boolean);

                if (!toolsOk) {
                    self.picoSdkSummary = ['incomplete', 'compiler packages missing']
                        .concat(meta)
                        .join(' · ');
                } else {
                    self.picoSdkSummary = ['ready'].concat(meta).join(' · ');
                }
            }
            self.__syncPicoSdkButtons();
            // Rebuild Build/Flash enablement when tools readiness changes.
            self.__syncPicoFirmwareItems();
            self.__syncPicoFirmwareBanner();
        };

        self.__ensurePicoDiskSpace = function() {
            if (!self.picoSdk || self.picoSdk.disk_ok !== false) {
                return true;
            }
            toast.error(
                'Not enough free disk space for Pico SDK install ('
                + self.__formatBytes(self.picoSdk.disk_free_bytes)
                + ' free, need '
                + self.__formatBytes(self.picoSdk.disk_required_bytes)
                + ')'
            );
            return false;
        };

        self.refreshPicoSdk = function(options) {
            options = options || {};
            const quiet = !!options.quiet;
            if (!quiet) {
                self.loading = true;
                self.__syncPicoSdkButtons();
            }
            return developerService.picoSdkInfo()
                .then(function(resp) {
                    self.__setPicoSdk(resp.data || {});
                    return resp;
                })
                .catch(function(err) {
                    if (!quiet) {
                        toast.error(err || 'Unable to read Pico SDK status');
                    }
                })
                .finally(function() {
                    if (!quiet) {
                        self.loading = false;
                    }
                    self.__syncPicoSdkButtons();
                });
        };

        self.__resetPicoSdkProgress = function() {
            self.picoSdkProgress = {
                step: null,
                label: '',
                index: 0,
                total: 0,
                percent: 0,
                done: false,
            };
            self.picoSdkProgressLabel = '';
        };

        self.installPicoSdk = function() {
            if (!self.__ensurePicoDiskSpace()) {
                return;
            }
            self.picoSdkBusy = true;
            self.__syncPicoSdkButtons();
            self.__resetPicoSdkProgress();
            self.picoSdkProgressLabel = 'Starting Pico SDK install…';
            toast.info('Installing Pico SDK — steps + console below (often 10+ minutes)');
            developerService.picoSdkInstall()
                .catch(function() {
                    self.picoSdkBusy = false;
                    self.__syncPicoSdkButtons();
                });
        };

        self.updatePicoSdk = function() {
            self.picoSdkBusy = true;
            self.__syncPicoSdkButtons();
            self.__resetPicoSdkProgress();
            self.picoSdkProgressLabel = 'Starting Pico SDK update…';
            toast.info('Updating Pico SDK — follow steps + console below');
            developerService.picoSdkUpdate()
                .catch(function() {
                    self.picoSdkBusy = false;
                    self.__syncPicoSdkButtons();
                });
        };

        self.uninstallPicoSdk = function() {
            self.loading = true;
            self.__syncPicoSdkButtons();
            developerService.picoSdkUninstall()
                .then(function(resp) {
                    self.__setPicoSdk(resp.data || { installed: false });
                    toast.success('Pico SDK uninstalled');
                })
                .finally(function() {
                    self.loading = false;
                    self.__syncPicoSdkButtons();
                });
        };

        self.__firmwareKindLabel = function(kind) {
            if (kind === 'uf2') {
                return 'UF2';
            }
            if (kind === 'micropython') {
                return 'MicroPython';
            }
            return kind || 'unknown';
        };

        self.__firmwareStatusLabel = function(item) {
            const kind = item && item.kind;
            const status = item && item.status;
            if (kind === 'micropython' || status === 'n/a') {
                return 'No build required';
            }
            if (status === 'missing') {
                return 'UF2 not built';
            }
            if (status === 'stale') {
                return 'Build does not match sources';
            }
            if (status === 'fresh') {
                return 'UF2 build is up to date';
            }
            return status || 'Unknown status';
        };

        self.__syncPicoFirmwareItems = function() {
            const items = (self.picoFirmwareStatus && self.picoFirmwareStatus.items) || [];
            const toolsReady = !!(self.picoSdk && self.picoSdk.installed && self.picoSdk.toolchain_ok);
            const busy = !!(self.loading || self.picoFirmwareBusy || self.picoSdkBusy);
            self.picoFirmwareItems = items.map(function(item) {
                const kindLabel = self.__firmwareKindLabel(item.kind);
                const isUf2 = item.kind === 'uf2';
                const isMpy = item.kind === 'micropython';
                const canBuild = isUf2 && toolsReady;
                const canFlash = isMpy || (isUf2 && item.status === 'fresh');
                const board = item.board
                    || (item.targets && item.targets.length ? item.targets[0] : null);
                const titleBits = [kindLabel];
                if (board) {
                    titleBits.push(board);
                }
                if (item.version) {
                    titleBits.push('v' + item.version);
                }
                const row = {
                    slug: item.slug,
                    kind: item.kind,
                    status: item.status,
                    version: item.version,
                    board: board,
                    targets: item.targets || [],
                    title: item.slug + ' (' + titleBits.join(' · ') + ')',
                    statusLabel: self.__firmwareStatusLabel(item),
                    canBuild: canBuild,
                    canFlash: canFlash,
                };
                row.buttons = [
                    {
                        label: 'Build',
                        icon: 'hammer',
                        tooltip: !isUf2
                            ? 'No UF2 build for this firmware'
                            : (!toolsReady
                                ? 'Install compilation tools first'
                                : ('Build ' + item.slug)),
                        disabled: busy || !canBuild,
                        click: function() { self.buildPicoFirmware(row); },
                    },
                    {
                        label: 'Flash',
                        icon: 'flash',
                        tooltip: !canFlash
                            ? (isUf2
                                ? 'Build the UF2 first'
                                : 'Cannot flash this firmware')
                            : ('Offer "' + item.slug + '" to CleepDesktop'),
                        disabled: busy || !canFlash,
                        click: function() { self.flashPicoFirmware(row); },
                    },
                ];
                return row;
            });
        };

        self.__applyPicoFirmwareStatus = function(data) {
            self.picoFirmwareStatus = data || null;
            self.__syncPicoFirmwareItems();
            self.__syncPicoFirmwareBanner();
        };

        self.refreshPicoFirmwareStatus = function(options) {
            const quiet = !!(options && options.quiet);
            if (!self.requireSelectedApp()) {
                return;
            }
            if (!quiet) {
                self.loading = true;
                // Drop a stuck busy flag from a previous build whose end
                // marker was missed, so Refresh always re-enables the row.
                self.picoFirmwareBusy = false;
                self.__syncPicoFirmwareItems();
                self.__syncPicoSdkButtons();
            }
            developerService.picoFirmwareStatus(self.config.moduleInDev)
                .then(function(resp) {
                    if (resp.data && resp.data.sdk) {
                        self.__setPicoSdk(resp.data.sdk);
                    }
                    self.__applyPicoFirmwareStatus(resp.data || {});
                })
                .finally(function() {
                    if (!quiet) {
                        self.loading = false;
                    }
                    // Buttons were built while loading/busy — refresh enablement.
                    self.__syncPicoFirmwareItems();
                    self.__syncPicoSdkButtons();
                });
        };

        self.buildPicoFirmware = function(fw) {
            if (!self.requireSelectedApp() || !fw || !fw.slug || !fw.canBuild) {
                return;
            }
            if (self.picoFirmwareBusy || self.picoSdkBusy) {
                toast.info('A firmware command is already running');
                return;
            }
            self.picoFirmwareBusy = true;
            self.__syncPicoFirmwareItems();
            self.__syncPicoSdkButtons();
            toast.info('Building "' + fw.slug + '" — follow the console below');
            developerService.picoFirmwareBuild(self.config.moduleInDev, fw.slug)
                .catch(function() {
                    self.picoFirmwareBusy = false;
                    self.__syncPicoFirmwareItems();
                    self.__syncPicoSdkButtons();
                });
        };

        self.flashPicoFirmware = function(fw) {
            if (!self.requireSelectedApp() || !fw || !fw.slug || !fw.canFlash) {
                return;
            }
            if (self.picoFirmwareBusy || self.picoSdkBusy) {
                toast.info('A firmware command is already running');
                return;
            }
            self.loading = true;
            self.__syncPicoFirmwareItems();
            self.__syncPicoSdkButtons();
            developerService.picoFirmwareFlash(self.config.moduleInDev, fw.slug)
                .then(function() {
                    toast.success(
                        'Offered to CleepDesktop — download popup or Flash Pico page '
                        + '(Pico on the PC). If nothing appears, open Flash Pico manually.'
                    );
                })
                .finally(function() {
                    self.loading = false;
                    self.__syncPicoFirmwareItems();
                    self.__syncPicoSdkButtons();
                });
        };

        /**
         * Normalize app name like cleep-cli modcreate (alnum, no leading digits, lower).
         */
        self.__normalizeApplicationName = function(value) {
            return String(value || '')
                .replace(/[^0-9a-zA-Z]+/g, '')
                .replace(/^[0-9]+/, '')
                .toLowerCase();
        };

        self.__resetWizard = function() {
            self.wizard = {
                tab: 'base',
                // Lock-ahead: only Base is clickable until Next unlocks the rest.
                disabledTabs: ['usage', 'infos', 'companion', 'build'],
                name: '',
                category: 'APPLICATION',
                tags: [],
                baseClass: 'CleepModule',
                deps: [],
                description: '',
                longDescription: '',
                url: '',
                firmware: null,
                creating: false,
                created: false,
                error: null,
                progress: 0,
            };
            self.wizardDepOptions = self.__modulesList(false).map(function(name) {
                return { value: name, label: name };
            });
        };

        self.wizardDepsSummary = function() {
            const deps = (self.wizard && self.wizard.deps) || [];
            if (!deps.length) {
                return 'none';
            }
            return deps.join(', ');
        };

        self.wizardNormalizedName = function() {
            return self.__normalizeApplicationName(self.wizard && self.wizard.name);
        };

        self.wizardProgressTitle = function() {
            if (!self.wizard) {
                return 'Create progress';
            }
            if (self.wizard.creating) {
                return 'Creating application';
            }
            if (self.wizard.created) {
                return 'Application created';
            }
            if (self.wizard.error) {
                return 'Creation failed';
            }
            return 'Create progress';
        };

        self.wizardProgressSubtitle = function() {
            if (!self.wizard) {
                return '';
            }
            if (self.wizard.creating) {
                return 'Scaffolding sources, syncing and registering the local app…';
            }
            if (self.wizard.created) {
                return 'Sources are on the device. Restart Cleep to load the new application.';
            }
            if (self.wizard.error) {
                return 'Fix the issue below, then click Create application to retry.';
            }
            return 'Waiting for Create application…';
        };

        self.__wizardCategory = function() {
            const id = self.wizard && self.wizard.category;
            return self.wizardCategories.find(function(entry) {
                return entry.id === id;
            }) || null;
        };

        self.wizardCategoryDescription = function() {
            const item = self.__wizardCategory();
            return item ? item.description : '';
        };

        self.wizardCategoryIcon = function() {
            const item = self.__wizardCategory();
            return item ? item.icon : 'information-outline';
        };

        self.__wizardBaseClass = function() {
            const id = self.wizard && self.wizard.baseClass;
            return self.wizardBaseClasses.find(function(entry) {
                return entry.id === id;
            }) || null;
        };

        self.wizardBaseClassDescription = function() {
            const item = self.__wizardBaseClass();
            return item ? item.description : '';
        };

        self.wizardBaseClassIcon = function() {
            const item = self.__wizardBaseClass();
            return item ? item.icon : 'puzzle-outline';
        };

        self.wizardTabIndex = function() {
            if (!self.wizard) {
                return 0;
            }
            const index = self.WIZARD_TABS.indexOf(self.wizard.tab);
            return index >= 0 ? index : 0;
        };

        self.__unlockWizardTab = function(tabId) {
            if (!self.wizard || !angular.isArray(self.wizard.disabledTabs)) {
                return;
            }
            const index = self.wizard.disabledTabs.indexOf(tabId);
            if (index !== -1) {
                self.wizard.disabledTabs.splice(index, 1);
            }
        };

        self.__lockWizardToBuild = function() {
            if (!self.wizard) {
                return;
            }
            self.wizard.disabledTabs = ['base', 'usage', 'infos', 'companion'];
            self.wizard.tab = 'build';
        };

        self.openCreateWizard = function() {
            self.__resetWizard();
            return $mdDialog.show({
                controller: function() { return self; },
                controllerAs: 'developerCtl',
                templateUrl: 'new-app.dialog.html',
                parent: angular.element(document.body),
                clickOutsideToClose: false,
                escapeToClose: false,
            });
        };

        self.cancelCreateWizard = function() {
            if (self.wizard && self.wizard.creating) {
                return;
            }
            $mdDialog.cancel();
        };

        self.wizardPrev = function() {
            if (!self.wizard || self.wizard.creating) {
                return;
            }
            const index = self.wizardTabIndex();
            if (index <= 0) {
                return;
            }
            self.wizard.tab = self.WIZARD_TABS[index - 1];
            self.wizard.error = null;
        };

        self.wizardNext = function() {
            if (!self.wizard || self.wizard.creating) {
                return;
            }
            if (self.wizard.tab === 'base') {
                const name = self.wizardNormalizedName();
                if (name.length < self.MIN_APPLICATION_NAME_LENGTH) {
                    toast.error(
                        'Application name must be at least '
                        + self.MIN_APPLICATION_NAME_LENGTH
                        + ' characters (lowercase letters/digits, start with a letter)'
                    );
                    return;
                }
                if (!self.wizard.category) {
                    toast.error('Please select a category');
                    return;
                }
                self.wizard.name = name;
            }
            if (self.wizard.tab === 'usage' && !self.wizard.baseClass) {
                toast.error('Please select an application type');
                return;
            }
            const index = self.wizardTabIndex();
            if (index < self.WIZARD_TABS.length - 1) {
                const next = self.WIZARD_TABS[index + 1];
                self.__unlockWizardTab(next);
                self.wizard.tab = next;
                self.wizard.error = null;
            }
        };

        self.wizardCreate = function() {
            if (!self.wizard || self.wizard.creating || self.wizard.created) {
                return;
            }
            const name = self.wizardNormalizedName();
            if (name.length < self.MIN_APPLICATION_NAME_LENGTH) {
                self.__unlockWizardTab('base');
                self.wizard.tab = 'base';
                toast.error('Invalid application name');
                return;
            }
            if (!self.wizard.baseClass) {
                self.__unlockWizardTab('usage');
                self.wizard.tab = 'usage';
                toast.error('Please select an application type');
                return;
            }
            self.wizard.creating = true;
            self.wizard.error = null;
            self.wizard.progress = 0;
            self.__lockWizardToBuild();
            self.loading = true;
            self.newApplicationName = name;
            developerService.createApplication(name, {
                baseClass: self.wizard.baseClass,
                category: self.wizard.category,
                tags: self.wizard.tags || [],
                deps: self.wizard.deps || [],
                description: self.wizard.description || '',
                longDescription: self.wizard.longDescription || '',
                url: self.wizard.url || '',
                firmware: self.wizard.firmware || null,
            })
                .then(function() {
                    self.wizard.created = true;
                    self.wizard.progress = 100;
                    self.modules = self.__modulesList(false);
                    if (self.modules.indexOf(name) === -1) {
                        self.modules = self.__modulesList(true);
                    }
                    // Surface toolbar "Restart" if register_local_module already
                    // flagged needrestart (event may have been missed while busy).
                    cleepService.reloadModuleConfig('system');
                })
                .catch(function(err) {
                    self.wizard.error =
                        err
                        || 'Application creation failed. Please retry.';
                    self.wizard.progress = 0;
                    // Allow revisiting previous steps to fix and retry.
                    self.wizard.disabledTabs = [];
                })
                .finally(function() {
                    self.wizard.creating = false;
                    self.loading = false;
                });
        };

        self.launchTests = function() {
            if (!self.requireSelectedApp()) {
                return;
            }
            self.loading = true;
            toast.loading(self.includeFunctionalTests
                ? 'Running unit + functional tests...'
                : 'Running unit tests...');
            developerService.launchTests(
                self.config.moduleInDev,
                !!self.includeFunctionalTests
            )
                .catch(function() {
                    toast.close();
                    self.loading = false;
                    toast.error('Unable to start unit tests');
                });
        };

        self.getLastCoverageReport = function() {
            if (!self.requireSelectedApp()) {
                return;
            }
            self.loading = true;
            toast.loading('Loading coverage report...');
            developerService.getLastCoverageReport(self.config.moduleInDev)
                .catch(function() {
                    toast.close();
                    self.loading = false;
                    toast.error('Unable to load coverage report');
                });
        };

        self._unsubscribers = self._unsubscribers || [];
        self._unsubscribers.push($rootScope.$on('developer.tests.finished', function(event, result) {
            toast.close();
            self.loading = false;
            if (result && result.warning) {
                toast.warning(result.message || 'Coverage below 70% — not enough for a release');
            } else if (result && result.ok) {
                toast.success('Tests finished');
            } else {
                toast.error('Tests finished with errors — see output');
            }
        }));

        self.generateApiDocumentation = function() {
            if (!self.requireSelectedApp()) {
                return;
            }
            self.loading = true;
            self.docsCheckError = null;
            toast.info('Generating API documentation. Please follow process in output');
            developerService.generateApiDocumentation(self.config.moduleInDev)
                .then(function(resp) {
                    if (resp.data) {
                        toast.info('Generating API documentation...');
                    }
                })
                .finally(function() {
                    self.loading = false;
                });
        };

        self.downloadApiDocumentation = function() {
            if (!self.requireSelectedApp()) {
                return;
            }
            self.docsCheckError = null;
            developerService.downloadApiDocumentation(self.config.moduleInDev);
        };

        self.generateDocumentation = function() {
            if (!self.requireSelectedApp()) {
                return;
            }
            self.loading = true;
            self.docsCheckError = null;
            toast.loading('Checking application documentation...');
            developerService.generateDocumentation(self.config.moduleInDev)
                .then(function(valid) {
                    if (!valid) {
                        self.docsCheckError =
                            'Documentation is invalid. Fix errors highlighted in the output below.';
                        toast.error('Documentation is invalid. Please fix it');
                    } else {
                        toast.success('Documentation is valid (warnings do not fail the check)');
                    }
                })
                .catch(function() {
                    self.docsCheckError =
                        'Documentation check failed. See Cleep logs or retry Check doc.';
                })
                .finally(function() {
                    self.loading = false;
                });
        };

        self.detectBreakingChanges = function() {
            if (!self.requireSelectedApp()) {
                return;
            }
            self.loading = true;
            toast.loading('Detecting breaking changes...');
            developerService.detectBreakingChanges(self.config.moduleInDev)
                .finally(function() {
                    self.loading = false;
                    toast.close();
                });
        };

        self.restartCleep = function() {
            $mdDialog.hide();
            systemService.restart();
        };

        self._unsubscribers = self._unsubscribers || [];
        self._unsubscribers.push($rootScope.$watchCollection(
            function() { return self.developerService.testsOutput; },
            function(output) {
                self.testsOutput = (!output || !output.length ? '' : output.join('\n'));
            },
        ));

        self._unsubscribers.push($rootScope.$watchCollection(
            function() { return self.developerService.docsOutput; },
            function(output) {
                self.docsOutput = (!output || !output.length ? '' : output.join('\n'));
                self.isDocsHtml = false;
            },
        ));

        self._unsubscribers.push($rootScope.$watchCollection(
            function() { return self.developerService.firmwareOutput; },
            function(output) {
                self.firmwareOutput = (!output || !output.length) ? '' : output.join('\n');
                if (!self.picoFirmwareBusy || !output || !output.length) {
                    return;
                }
                const tail = output.slice(-8).join('\n');
                if (tail.indexOf('Firmware command completed successfully') !== -1) {
                    self.picoFirmwareBusy = false;
                    self.__syncPicoFirmwareItems();
                    self.__syncPicoSdkButtons();
                    toast.success('Firmware build finished');
                    self.refreshPicoFirmwareStatus({ quiet: true });
                } else if (tail.indexOf('Firmware command failed') !== -1
                    || tail.indexOf('Firmware command was killed') !== -1) {
                    self.picoFirmwareBusy = false;
                    self.__syncPicoFirmwareItems();
                    self.__syncPicoSdkButtons();
                    toast.error('Firmware build failed — see console');
                }
            },
        ));

        self._unsubscribers.push($rootScope.$watch(
            function() { return self.developerService.picoProgress; },
            function(progress, oldProgress) {
                if (!progress) {
                    return;
                }
                self.picoSdkProgress = {
                    step: progress.step || null,
                    label: progress.label || '',
                    index: progress.index || 0,
                    total: progress.total || 0,
                    percent: typeof progress.percent === 'number' ? progress.percent : 0,
                    done: !!progress.done,
                };
                if (progress.label) {
                    self.picoSdkProgressLabel = progress.label;
                }
                // First watch fire (new === old) only syncs UI — no stale done toast.
                const isInitial = progress === oldProgress;
                if (progress.done || progress.step === 'failed') {
                    self.picoSdkBusy = false;
                    self.__syncPicoSdkButtons();
                    if (isInitial) {
                        return;
                    }
                    if (progress.done) {
                        self.picoSdkProgress.percent = 100;
                        // Optimistic: unlock UI immediately; refresh quietly
                        // (do not set loading — that disables every page button).
                        self.picoSdk = self.picoSdk || {};
                        self.picoSdk.installed = true;
                        self.refreshPicoSdk({ quiet: true });
                        toast.success('Pico SDK operation finished');
                    } else if (progress.step === 'failed') {
                        toast.error(progress.label || 'Pico SDK operation failed');
                    }
                } else if (progress.step) {
                    self.picoSdkBusy = true;
                    self.__syncPicoSdkButtons();
                }
            },
            true
        ));

        self._unsubscribers.push($rootScope.$watch(
            function() { return self.developerService.checkProgress; },
            function(progress) {
                if (!progress || !self.analyzing) {
                    return;
                }
                self.analyzeProgress = progress.percent || 0;
                self.analyzeProgressLabel = progress.label || self.analyzeProgressLabel;
            },
            true
        ));

        self._unsubscribers.push($rootScope.$watch(
            function() { return self.developerService.buildProgress; },
            function(progress) {
                if (!progress) {
                    return;
                }
                self.buildProgress = progress.percent || 0;
                self.buildProgressLabel = progress.label || self.buildProgressLabel;
                self.buildProgressStep = progress.step || self.buildProgressStep;
                if (!progress.done) {
                    if (progress.step) {
                        self.building = true;
                    }
                    // Keep cancel enabled (config-progress disables at 0 and 100)
                    if (self.buildProgress <= 0) {
                        self.buildProgress = 5;
                    } else if (self.buildProgress >= 100) {
                        self.buildProgress = 99;
                    }
                    return;
                }
                var wasBuilding = self.building;
                self.building = false;
                if (progress.success) {
                    var readyModule = self.config.moduleInDev
                        || developerService.buildingModule
                        || developerService.lastBuiltModule;
                    developerService.markPackageReady(readyModule, progress.package);
                    self.packageBuilt = true;
                    self.__setBuildError(null);
                    // Success is shown as a green card in the build status slot (no toast).
                    if (wasBuilding) {
                        cleepService.reloadModuleConfig('developer').then(function(config) {
                            self.__configRpcDone = true;
                            self.setConfig(config);
                        });
                    }
                } else if (progress.cancelled) {
                    developerService.clearPackageReady();
                    self.packageBuilt = false;
                    self.__setBuildError(null);
                    if (wasBuilding) {
                        toast.info(progress.label || 'Build cancelled');
                    }
                } else if (wasBuilding) {
                    developerService.clearPackageReady();
                    self.packageBuilt = false;
                    self.__setBuildError(
                        progress.error || progress.label || 'Build failed. Check Cleep logs.'
                    );
                }
            },
            true
        ));

        self._unsubscribers.push($rootScope.$watch(
            function() { return self.developerService.syncInProgress; },
            function(now, prev) {
                if (prev && !now) {
                    self.__refreshReleaseState();
                }
            }
        ));

        self._unsubscribers.push($rootScope.$watchCollection(
            function() { return self.developerService.docsHtml; },
            function(output) {
                self.docsOutput = (!output || !output.length ? '' : output);
                self.isDocsHtml = true;
            },
        ));

        self._unsubscribers.push($rootScope.$watchCollection(
            function() { return self.developerService.breakingChanges; },
            function(output) {
                if (!output || !Object.keys(output).length) {
                    self.breakingChanges = undefined;
                    return;
                }
                self.breakingChanges = developerService.breakingChangesToHtml(output);
            },
        ));
    }];

    return {
        templateUrl: 'developer.config.html',
        replace: true,
        controller: developerController,
        controllerAs: '$ctrl',
    };
}]);

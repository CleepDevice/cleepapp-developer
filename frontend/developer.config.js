/**
 * Developer configuration component
 * Firmware / Tests / Documentation / Breaking / Release / Guidelines / Helpers
 */
angular
.module('Cleep')
.directive('developerConfigComponent', ['$rootScope', 'toastService', 'cleepService', 'developerService', 'systemService', '$sce', '$q', '$mdDialog', '$window', '$timeout',
function($rootScope, toast, cleepService, developerService, systemService, $sce, $q, $mdDialog, $window, $timeout) {

    var developerController = ['$scope', function($scope) {
        var self = this;
        self.developerService = developerService;
        self.config = {
            moduleInDev: null
        };
        self.selectedModule = null;
        self.modules = [];
        self.embeddedInDesktop = cleepService.isEmbeddedInDesktop();
        self.checkData = null;
        self.selectedTab = 'firmware';
        self.newApplicationName = '';
        self.loading = false;
        self.analyzeError = null;
        self.wizard = null;
        self.WIZARD_TABS = ['name', 'type', 'firmware', 'build'];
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
        self.docsOutput = undefined;
        self.firmwareOutput = undefined;
        self.isDocsHtml = false;
        self.docsCheckError = null;
        self.breakingChanges = undefined;
        self.MIN_APPLICATION_NAME_LENGTH = 3;
        self.picoSdk = { installed: false };
        self.picoSdkSummary = '';
        self.picoFirmwareStatus = null;
        self.picoFirmwareItems = [];
        self.picoFirmwareLabels = [];

        self.$onInit = function() {
            cleepService.getModuleConfig('developer')
                .then(function(config) {
                    self.setConfig(config);
                    self.modules = self.__modulesList(false);
                    if (self.config.moduleInDev && self.modules.indexOf(self.config.moduleInDev) === -1) {
                        self.modules = self.__modulesList(true);
                    }
                });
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
            }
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
                    self.setConfig(config);
                    self.checkData = null;
                    self.analyzeError = null;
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

        self.__errorsCount = function(data) {
            return self.__sectionList(data.backend && data.backend.errors).length
                + self.__sectionList(data.frontend && data.frontend.errors).length
                + self.__sectionList(data.tests && data.tests.errors).length
                + self.__sectionList(data.scripts && data.scripts.errors).length
                + self.__sectionList(data.breaking_changes && data.breaking_changes.errors).length
                + self.__sectionList(data.firmwares && data.firmwares.errors).length;
        };

        self.__warningsCount = function(data) {
            return self.__sectionList(data.backend && data.backend.warnings).length
                + self.__sectionList(data.frontend && data.frontend.warnings).length
                + self.__sectionList(data.tests && data.tests.warnings).length
                + self.__sectionList(data.scripts && data.scripts.warnings).length
                + self.__sectionList(data.breaking_changes && data.breaking_changes.warnings).length
                + self.__sectionList(data.firmwares && data.firmwares.warnings).length;
        };

        self.analyzeApplication = function() {
            if (!self.requireSelectedApp()) {
                return;
            }

            self.loading = true;
            self.analyzeError = null;
            self.checkData = null;

            toast.loading('Analyzing application...');
            developerService.checkApplication(self.config.moduleInDev)
                .then(function(resp) {
                    const data = resp.data || {};
                    data.backend = data.backend || { errors: [], warnings: [], metadata: { urls: {} } };
                    data.frontend = data.frontend || { errors: [], warnings: [] };
                    data.scripts = data.scripts || { errors: [], warnings: [] };
                    data.tests = data.tests || { errors: [], warnings: [] };
                    data.changelog = data.changelog || {};
                    data.breaking_changes = data.breaking_changes || { errors: [], warnings: [] };
                    data.firmwares = data.firmwares || { errors: [], warnings: [], count: 0 };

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

                    data.errorsCount = self.__errorsCount(data);
                    data.warningsCount = self.__warningsCount(data);
                    data.versionOk = !data.changelog.unreleased
                        && data.changelog.version === data.backend.metadata.version;
                    data.uf2Ready = !(data.firmwares && data.firmwares.uf2_ready === false);
                    data.uf2BlockingText = (data.firmwares && data.firmwares.uf2_blocking
                        && data.firmwares.uf2_blocking.length)
                        ? data.firmwares.uf2_blocking.join(' · ')
                        : '';

                    self.checkData = data;
                    self.selectedTab = 'release';
                }, function(error) {
                    self.analyzeError = error;
                })
                .finally(function() {
                    toast.close();
                    self.loading = false;
                });
        };

        self.__buildHref = function(url) {
            if (!url) {
                return null;
            }
            return '<a href="' + url + '" target="_blank">' + url + '</a>';
        };

        self.buildApplication = function() {
            if (!self.checkData || !self.requireSelectedApp()) {
                return;
            }

            self.loading = true;
            toast.loading('Building application...');
            developerService.buildApplication(self.config.moduleInDev, 30)
                .then(function() {
                    return developerService.downloadApplication();
                }, function() {
                    return $q.reject('stop-chain');
                })
                .then(function() {
                    toast.success('Application built successfully');
                }, function(err) {
                    if (err !== 'stop-chain') {
                        console.error('Download failed:', err);
                        toast.error('Download failed');
                    }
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
            self.refreshPicoSdk();
            if (self.config.moduleInDev) {
                self.refreshPicoFirmwareStatus();
            }
        };

        self.__setPicoSdk = function(info) {
            self.picoSdk = info || { installed: false };
            if (!info) {
                self.picoSdkSummary = '';
                return;
            }
            self.picoSdkSummary = [
                info.installed ? 'installed' : 'not installed',
                info.version ? ('version ' + info.version) : null,
                info.revision ? ('rev ' + info.revision) : null,
                info.updated_at ? ('updated ' + info.updated_at) : null,
                'toolchain ' + (info.toolchain_ok ? 'ok' : 'missing'),
            ].filter(Boolean).join(' · ');
        };

        self.refreshPicoSdk = function() {
            self.loading = true;
            developerService.picoSdkInfo()
                .then(function(resp) {
                    self.__setPicoSdk(resp.data || {});
                })
                .finally(function() {
                    self.loading = false;
                });
        };

        self.installPicoSdk = function() {
            self.loading = true;
            toast.info('Installing Pico SDK — follow the console below');
            developerService.picoSdkInstall()
                .finally(function() {
                    self.loading = false;
                });
        };

        self.updatePicoSdk = function() {
            self.loading = true;
            toast.info('Updating Pico SDK — follow the console below');
            developerService.picoSdkUpdate()
                .finally(function() {
                    self.loading = false;
                });
        };

        self.uninstallPicoSdk = function() {
            self.loading = true;
            developerService.picoSdkUninstall()
                .then(function(resp) {
                    self.__setPicoSdk(resp.data || { installed: false });
                    toast.success('Pico SDK uninstalled');
                })
                .finally(function() {
                    self.loading = false;
                });
        };

        self.__applyPicoFirmwareStatus = function(data) {
            self.picoFirmwareStatus = data || null;
            self.picoFirmwareItems = (data && data.items) || [];
            self.picoFirmwareLabels = self.picoFirmwareItems.map(function(item) {
                return item.slug + ' [' + item.kind + '] ' + item.status
                    + (item.message ? (' — ' + item.message) : '');
            });
        };

        self.refreshPicoFirmwareStatus = function() {
            if (!self.requireSelectedApp()) {
                return;
            }
            self.loading = true;
            developerService.picoFirmwareStatus(self.config.moduleInDev)
                .then(function(resp) {
                    self.__applyPicoFirmwareStatus(resp.data || {});
                    if (resp.data && resp.data.sdk) {
                        self.__setPicoSdk(resp.data.sdk);
                    }
                })
                .finally(function() {
                    self.loading = false;
                });
        };

        self.buildPicoFirmwares = function() {
            if (!self.requireSelectedApp()) {
                return;
            }
            self.loading = true;
            toast.info('Building UF2 firmwares — follow the console below');
            developerService.picoFirmwareBuild(self.config.moduleInDev)
                .finally(function() {
                    self.loading = false;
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
                tab: 'name',
                // Lock-ahead: only Name is clickable until Next unlocks the rest.
                disabledTabs: ['type', 'firmware', 'build'],
                name: '',
                category: 'APPLICATION',
                tags: [],
                baseClass: 'CleepModule',
                withFirmware: false,
                creating: false,
                created: false,
                error: null,
                progress: 0,
            };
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
            self.wizard.disabledTabs = ['name', 'type', 'firmware'];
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
            if (self.wizard.tab === 'name') {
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
            if (self.wizard.tab === 'type' && !self.wizard.baseClass) {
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
                self.__unlockWizardTab('name');
                self.wizard.tab = 'name';
                toast.error('Invalid application name');
                return;
            }
            if (!self.wizard.baseClass) {
                self.__unlockWizardTab('type');
                self.wizard.tab = 'type';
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
                withFirmware: !!self.wizard.withFirmware,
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
            toast.loading('Running unit tests...');
            developerService.launchTests(self.config.moduleInDev)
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

        $rootScope.$on('developer.tests.finished', function(event, result) {
            toast.close();
            self.loading = false;
            if (result && result.ok) {
                toast.success('Tests finished');
            } else {
                toast.error('Tests finished with errors — see output');
            }
        });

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

        $rootScope.$watchCollection(
            function() { return self.developerService.testsOutput; },
            function(output) {
                self.testsOutput = (!output || !output.length ? '' : output.join('\n'));
            },
        );

        $rootScope.$watchCollection(
            function() { return self.developerService.docsOutput; },
            function(output) {
                self.docsOutput = (!output || !output.length ? '' : output.join('\n'));
                self.isDocsHtml = false;
            },
        );

        $rootScope.$watchCollection(
            function() { return self.developerService.firmwareOutput; },
            function(output) {
                self.firmwareOutput = (!output || !output.length) ? '' : output.join('\n');
            },
        );

        $rootScope.$watchCollection(
            function() { return self.developerService.docsHtml; },
            function(output) {
                self.docsOutput = (!output || !output.length ? '' : output);
                self.isDocsHtml = true;
            },
        );

        $rootScope.$watchCollection(
            function() { return self.developerService.breakingChanges; },
            function(output) {
                if (!output || !Object.keys(output).length) {
                    self.breakingChanges = undefined;
                    return;
                }
                self.breakingChanges = developerService.breakingChangesToHtml(output);
            },
        );
    }];

    return {
        templateUrl: 'developer.config.html',
        replace: true,
        controller: developerController,
        controllerAs: '$ctrl',
    };
}]);

/**
 * Developer service
 * Handle developer module requests
 */
angular
.module('Cleep')
.service('developerService', ['$q', '$rootScope', 'rpcService', 'cleepService', '$window', '$timeout', 'blockUI', 'toastService',
function($q, $rootScope, rpcService, cleepService, $window, $timeout, blockUI, toast) {
    var self = this;
    self.testsOutput = [];
    self.docsOutput = [];
    self.firmwareOutput = [];
    self.docsHtml = "";
    self.breakingChanges = {};
    self.syncInProgress = false;
    self.testsRunning = false;
    self.testsLastResult = null;
    self.checkProgress = {
        step: null,
        label: '',
        index: 0,
        total: 0,
        percent: 0,
    };
    self.buildProgress = {
        step: null,
        label: '',
        percent: 0,
        done: false,
        success: false,
        cancelled: false,
        error: null,
    };
    // Survives leave→return of the config page (component is destroyed).
    self.buildingModule = null;
    self.lastBuiltModule = null;
    self.packageReady = false;
    self.lastCheckModule = null;
    self.lastCheckData = null;
    self.picoProgress = {
        step: null,
        label: '',
        index: 0,
        total: 0,
        percent: 0,
        done: false,
    };

    /** Cap streamed console lines so Angular digests stay responsive. */
    self.FIRMWARE_OUTPUT_MAX_LINES = 400;

    /**
     * Append event messages without string-as-array corruption.
     */
    self.__appendMessages = function(target, messages, maxLines) {
        if (messages == null) {
            return;
        }
        if (Array.isArray(messages)) {
            Array.prototype.push.apply(target, messages);
        } else {
            target.push(String(messages));
        }
        if (maxLines && target.length > maxLines) {
            target.splice(0, target.length - maxLines);
        }
    };

    /**
     * Check application
     */
    self.checkApplication = function(moduleName) {
        // Sequential CLI checks + firmwares; allow headroom beyond per-step timeouts.
        return rpcService.sendCommand('check_application', 'developer', {'module_name':moduleName}, 90);
    };

    /**
     * Start building application package (async; follow developer.build.progress)
     */
    self.buildApplication = function(moduleName, data) {
        self.buildingModule = moduleName || null;
        self.lastBuiltModule = null;
        self.packageReady = false;
        self.buildProgress = {
            step: 'starting',
            label: 'Starting build…',
            percent: 5,
            done: false,
            success: false,
            cancelled: false,
            error: null,
        };
        return rpcService.sendCommand('build_application', 'developer', {'module_name': moduleName}, 15);
    };

    /**
     * Mark current session package as downloadable (leave→return safe).
     */
    self.markPackageReady = function(moduleName, packagePath) {
        if (!moduleName) {
            return;
        }
        self.lastBuiltModule = moduleName;
        self.packageReady = true;
        var entry = cleepService.modules && cleepService.modules.developer;
        if (entry && entry.config) {
            entry.config.lastbuild = {
                module: moduleName,
                package: packagePath || (entry.config.lastbuild && entry.config.lastbuild.package) || true,
            };
        }
    };

    /**
     * Clear session package pointer (new build / cancel / other module).
     */
    self.clearPackageReady = function() {
        self.packageReady = false;
        self.lastBuiltModule = null;
    };

    /**
     * Keep last Analyze report for leave→return (unlocks Build without re-click).
     */
    self.markCheckData = function(moduleName, checkData) {
        if (!moduleName || !checkData) {
            return;
        }
        self.lastCheckModule = moduleName;
        self.lastCheckData = checkData;
    };

    /**
     * Drop cached Analyze report (module switch / failed analyze).
     */
    self.clearCheckData = function() {
        self.lastCheckModule = null;
        self.lastCheckData = null;
    };

    /**
     * Cancel the running application build
     */
    self.cancelBuild = function() {
        return rpcService.sendCommand('cancel_build', 'developer', {}, 10);
    };

    /**
     * Download application package
     */
    self.downloadApplication = function() {
        return rpcService.download('download_application', 'developer');
    };

    /**
     * Ask CleepDesktop to open the market publish flow
     */
    self.publishApplication = function(moduleName, version) {
        return rpcService.sendCommand('publish_application', 'developer', {
            module_name: moduleName,
            version: version || '',
        }, 15);
    };

    /**
     * Select application for development
     */
    self.selectApplicationForDevelopment = function(moduleName) {
        return rpcService.sendCommand('select_application_for_development', 'developer', {'module_name': moduleName}, 10);
    };

    /**
     * Clone/pull official Cleep core into /root/cleep-dev (cleep-cli coreget).
     * Can overwrite local workspace sources.
     */
    self.syncCoreSources = function() {
        return rpcService.sendCommand('sync_core_sources', 'developer', {}, 300);
    };

    /**
     * Create new application skeleton
     */
    self.createApplication = function(moduleName, options) {
        options = options || {};
        return rpcService.sendCommand('create_application', 'developer', {
            'module_name': moduleName,
            'base_class': options.baseClass || 'CleepModule',
            'category': options.category || 'APPLICATION',
            'tags': options.tags || [],
            'deps': options.deps || [],
            'description': options.description || '',
            'long_description': options.longDescription || '',
            'url': options.url || '',
            'firmware': options.firmware || null,
        }, 60);
    };

    /**
     * Launch unit tests (and optional functional tests). Coverage gate is checked after unit tests.
     */
    self.launchTests = function(moduleName, includeFunctional) {
        self.testsOutput.splice(0, self.testsOutput.length);
        self.testsRunning = true;
        self.testsLastResult = null;
        return rpcService.sendCommand('launch_tests', 'developer', {
            'module_name': moduleName,
            'include_functional': !!includeFunctional,
        })
            .catch(function(err) {
                self.testsRunning = false;
                throw err;
            });
    };

    /**
     * Get last coverage report
     */
    self.getLastCoverageReport = function(moduleName) {
        self.testsOutput.splice(0, self.testsOutput.length);
        self.testsRunning = true;
        self.testsLastResult = null;
        return rpcService.sendCommand('get_last_coverage_report', 'developer', {'module_name': moduleName})
            .catch(function(err) {
                self.testsRunning = false;
                throw err;
            });
    };

    self.__onTestsOutputMessages = function(messages) {
        const lines = Array.isArray(messages) ? messages : [messages];
        for (const line of lines) {
            const text = String(line == null ? '' : line);
            if (text.indexOf('===== Done =====') !== -1) {
                self.testsRunning = false;
                self.testsLastResult = { ok: true };
                $rootScope.$broadcast('developer.tests.finished', self.testsLastResult);
                return;
            }
            if (text.indexOf('===== Coverage below release threshold') !== -1) {
                self.testsRunning = false;
                self.testsLastResult = {
                    ok: true,
                    warning: true,
                    message: 'Coverage below 70% — not enough for a release (see console)',
                };
                $rootScope.$broadcast('developer.tests.finished', self.testsLastResult);
                return;
            }
            if (text.indexOf('===== Tests execution crashes') !== -1) {
                self.testsRunning = false;
                self.testsLastResult = { ok: false, message: text };
                $rootScope.$broadcast('developer.tests.finished', self.testsLastResult);
                return;
            }
        }
    };

    /**
     * Generate API documentation
     */
    self.generateApiDocumentation = function(moduleName) {
        self.__resetDoc();
        return rpcService.sendCommand('generate_api_documentation', 'developer', {'module_name': moduleName});
    };

    /**
     * Download html API documentation
     */
    self.downloadApiDocumentation = function(moduleName) {
        self.__resetDoc();
        return rpcService.download('download_api_documentation', 'developer', {'module_name': moduleName});
    };

    /**
     * Generate documentation
     */
    self.generateDocumentation = function(moduleName) {
        self.__resetDoc();
        return rpcService.sendCommand('generate_documentation', 'developer', {'module_name': moduleName}, 15)
            .then((resp) => {
                if (!resp.error) {
                    self.docsHtml = self.__checkDocToHtml(resp.data.doc, resp.data.check);
                }

                return resp.data.valid;
            });
    };

    /**
     * Detect breaking changes
     */
    self.detectBreakingChanges = function(moduleName) {
        return rpcService.sendCommand('detect_breaking_changes', 'developer', {'module_name': moduleName}, 30)
            .then((resp) => {
                if (!resp.error) {
                    self.breakingChanges = resp.data;
                }
            });
    };

    /**
     * Transform breaking-changes check result to HTML (same visual language as doc report).
     */
    self.breakingChangesToHtml = function(result) {
        result = result || {};
        const errors = result.errors || [];
        const warnings = result.warnings || [];
        const errorCount = errors.length;
        const warnCount = warnings.length;
        const status = errorCount ? 'error' : (warnCount ? 'warn' : 'ok');
        const statusLabel = status === 'error'
            ? 'breaking changes'
            : (status === 'warn' ? 'warnings only' : 'compatible');

        let html = '<div class="doc-report breaking-report">';
        html += '<div class="doc-report-summary">';
        html += '<span class="doc-badge doc-badge-' + status + '">' + statusLabel + '</span>';
        html += '<span class="' + (errorCount ? 'doc-summary-error' : '') + '">'
            + errorCount + ' breaking change' + (errorCount === 1 ? '' : 's') + '</span>';
        html += '<span class="' + (warnCount ? 'doc-summary-warn' : '') + '">'
            + warnCount + ' warning' + (warnCount === 1 ? '' : 's') + '</span>';
        html += '</div>';

        if (!errorCount && !warnCount) {
            html += '<div class="doc-cmd doc-cmd-ok">';
            html += '<p class="doc-cmd-short">No breaking changes or warnings detected '
                + 'against the latest published documentation.</p>';
            html += '</div></div>';
            return html;
        }

        const groups = self.__groupBreakingMessages(errors, warnings);
        for (const group of groups) {
            const groupStatus = group.errors.length
                ? 'error'
                : (group.warnings.length ? 'warn' : 'ok');
            html += '<div class="doc-cmd doc-cmd-' + groupStatus + '">';
            html += '<div class="doc-cmd-header">';
            if (group.command) {
                html += '<code class="doc-cmd-name">'
                    + self.__specialsToHtml(group.command) + '</code>';
            } else {
                html += '<span class="doc-cmd-short">Other</span>';
            }
            const badge = group.errors.length
                ? 'breaking'
                : (group.warnings.length ? 'warnings' : 'ok');
            html += '<span class="doc-badge doc-badge-' + groupStatus + '">' + badge + '</span>';
            html += '</div>';

            if (group.errors.length) {
                html += '<div class="doc-alerts"><div class="doc-section-label">Breaking changes</div>';
                for (const msg of group.errors) {
                    html += '<div class="doc-alert doc-alert-error">'
                        + self.__specialsToHtml(msg) + '</div>';
                }
                html += '</div>';
            }
            if (group.warnings.length) {
                html += '<div class="doc-alerts"><div class="doc-section-label">Warnings</div>';
                for (const msg of group.warnings) {
                    html += '<div class="doc-alert doc-alert-warn">'
                        + self.__specialsToHtml(msg) + '</div>';
                }
                html += '</div>';
            }
            html += '</div>';
        }

        html += '</div>';
        return html;
    };

    self.__groupBreakingMessages = function(errors, warnings) {
        const byCommand = {};
        const order = [];

        const push = function(kind, raw) {
            const text = String(raw || '');
            const match = text.match(/^Command\s+(\S+)\s+([\s\S]*)$/i);
            const command = match ? match[1] : null;
            const detail = match ? match[2] : text;
            const key = command || '';
            if (!byCommand[key]) {
                byCommand[key] = { command: command, errors: [], warnings: [] };
                order.push(key);
            }
            byCommand[key][kind].push(detail);
        };

        for (const error of errors) {
            push('errors', error);
        }
        for (const warning of warnings) {
            push('warnings', warning);
        }

        return order.map(function(key) { return byCommand[key]; });
    };

    /**
     * Reset docs variables
     */
    self.__resetDoc = function() {
        self.docsOutput.splice(0, self.docsOutput.length);
        self.docsHtml = "";
    };

    /**
     * Transform check doc from json to html
     */
    self.__checkDocToHtml = function(doc, check) {
        doc = doc || {};
        check = check || {};

        let errorCount = 0;
        let warnCount = 0;
        for (const fnName of Object.keys(doc)) {
            errorCount += (check[fnName]?.errors || []).length;
            warnCount += (check[fnName]?.warnings || []).length;
        }

        let html = '<div class="doc-report">';
        html += '<div class="doc-report-summary">';
        html += '<span>' + Object.keys(doc).length + ' commands</span>';
        html += '<span class="' + (errorCount ? 'doc-summary-error' : '') + '">'
            + errorCount + ' error' + (errorCount === 1 ? '' : 's') + '</span>';
        html += '<span class="' + (warnCount ? 'doc-summary-warn' : '') + '">'
            + warnCount + ' warning' + (warnCount === 1 ? '' : 's') + '</span>';
        html += '</div>';

        if (check.error) {
            html += '<div class="doc-alert doc-alert-error">'
                + self.__specialsToHtml(String(check.error)) + '</div>';
        }

        for (const [fnName, data] of Object.entries(doc)) {
            const errors = check[fnName]?.errors || [];
            const warns = check[fnName]?.warnings || [];
            const status = errors.length ? 'error' : (warns.length ? 'warn' : 'ok');
            const statusLabel = status === 'error' ? 'errors' : (status === 'warn' ? 'warnings' : 'ok');

            html += '<div class="doc-cmd doc-cmd-' + status + '">';
            html += '<div class="doc-cmd-header">';
            html += '<code class="doc-cmd-name">' + self.__specialsToHtml(fnName) + '</code>';
            html += '<span class="doc-badge doc-badge-' + status + '">' + statusLabel + '</span>';
            html += '</div>';

            const shortDesc = data.descriptions?.short;
            const longDesc = data.descriptions?.long;
            if (shortDesc) {
                html += '<p class="doc-cmd-short">' + self.__specialsToHtml(shortDesc) + '</p>';
            }
            if (longDesc) {
                html += '<p class="doc-cmd-long">' + self.__specialsToHtml(longDesc) + '</p>';
            }
            if (data.deprecated) {
                html += '<div class="doc-alert doc-alert-warn">Deprecated: '
                    + self.__specialsToHtml(String(data.deprecated)) + '</div>';
            }

            html += self.__docGenerateHtmlAlerts('error', errors);
            html += self.__docGenerateHtmlAlerts('warn', warns);
            html += self.__docGenerateHtmlArgs(data.args);
            html += self.__docGenerateHtmlReturns(data.returns);
            html += self.__docGenerateHtmlRaises(data.raises);
            html += '</div>';
        }

        html += '</div>';
        return html;
    };

    self.__docGenerateHtmlAlerts = function(kind, items) {
        if (!items?.length) {
            return '';
        }
        const title = kind === 'error' ? 'Errors' : 'Warnings';
        let html = '<div class="doc-alerts">';
        html += '<div class="doc-section-label">' + title + '</div>';
        for (const item of items) {
            html += '<div class="doc-alert doc-alert-' + kind + '">'
                + self.__specialsToHtml(String(item)) + '</div>';
        }
        html += '</div>';
        return html;
    };

    self.__docGenerateHtmlArgs = function(args) {
        if (!args?.length) {
            return '';
        }
        let html = '<div class="doc-section"><div class="doc-section-label">Arguments</div>';
        for (const arg of args) {
            html += '<div class="doc-param">';
            html += '<div class="doc-param-head">';
            html += '<code>' + self.__specialsToHtml(arg.name || '') + '</code>';
            html += self.__docTypeBadge(arg.type);
            if (arg.optional) {
                html += '<span class="doc-pill">optional</span>';
            }
            if (arg.default !== null && arg.default !== undefined) {
                html += '<span class="doc-pill">default: '
                    + self.__specialsToHtml(String(arg.default)) + '</span>';
            }
            html += '</div>';
            if (arg.description) {
                html += '<p class="doc-param-desc">'
                    + self.__specialsToHtml(arg.description) + '</p>';
            }
            html += self.__docGenerateHtmlFormats(arg.formats);
            html += '</div>';
        }
        html += '</div>';
        return html;
    };

    self.__docGenerateHtmlReturns = function(returns) {
        if (!returns?.length) {
            return '';
        }
        let html = '<div class="doc-section"><div class="doc-section-label">Returns</div>';
        for (const ret of returns) {
            html += '<div class="doc-param">';
            html += '<div class="doc-param-head">' + self.__docTypeBadge(ret.type) + '</div>';
            if (ret.description) {
                html += '<p class="doc-param-desc">'
                    + self.__specialsToHtml(ret.description) + '</p>';
            }
            html += self.__docGenerateHtmlFormats(ret.formats);
            html += '</div>';
        }
        html += '</div>';
        return html;
    };

    self.__docGenerateHtmlRaises = function(raises) {
        if (!raises?.length) {
            return '';
        }
        let html = '<div class="doc-section"><div class="doc-section-label">Raises</div>';
        for (const raise of raises) {
            html += '<div class="doc-param">';
            html += '<div class="doc-param-head">' + self.__docTypeBadge(raise.type) + '</div>';
            if (raise.description) {
                html += '<p class="doc-param-desc">'
                    + self.__specialsToHtml(raise.description) + '</p>';
            }
            html += '</div>';
        }
        html += '</div>';
        return html;
    };

    self.__docTypeBadge = function(type) {
        if (!type) {
            return '';
        }
        return '<span class="doc-type">' + self.__specialsToHtml(String(type)) + '</span>';
    };

    self.__docGenerateHtmlFormats = function(formats) {
        if (!formats?.length) {
            return '';
        }
        let html = '<div class="doc-formats">';
        for (const format of formats) {
            html += '<code class="doc-format">' + self.__specialsToHtml(String(format)) + '</code>';
        }
        html += '</div>';
        return html;
    };

    /**
     * Encode specials chars to HTML
     */
    self.__specialsToHtml = function (raw) {
        if (raw == null) {
            return '';
        }
        return String(raw).replace(/[\u00A0-\u9999<>\&]/g, function(i) {
            return '&#'+i.charCodeAt(0)+';';
        });
    };

    /**
     * Watch for config changes
     */
    /*$rootScope.$watchCollection(function() {
        return cleepService.modules['developer'];
    }, function(newConfig, oldConfig) {
        if( newConfig ) {
        }
    });*/

    /**
     * Catch cleep-cli stoped events
     **/
    $rootScope.$on('developer.frontend.restart', function(event, uuid, params) {
        $timeout(() => { $window.location.reload(true); }, 1000);
    });

    /**
     * Watch sync feedback (cleep-cli watch): show overlay as soon as files change,
     * before the quiet period ends and rsync runs.
     */
    $rootScope.$on('developer.sync.started', function() {
        // blockUI start/stop is refcounted — ignore duplicate started events.
        if (self.syncInProgress) {
            return;
        }
        self.syncInProgress = true;
        blockUI.start({
            message: 'Synchronizing sources...',
            submessage: 'Waiting for files to settle, then applying changes.',
            spinner: true,
            icon: null,
        });
    });

    $rootScope.$on('developer.sync.done', function() {
        if (!self.syncInProgress) {
            return;
        }
        self.syncInProgress = false;
        blockUI.stop();
        toast.success('Sources synchronized');
    });

    $rootScope.$on('developer.sync.failed', function() {
        if (!self.syncInProgress) {
            return;
        }
        self.syncInProgress = false;
        blockUI.stop();
        toast.error('Source synchronization failed');
    });

    /**
     * Catch tests events
     */
    $rootScope.$on('developer.tests.output', function(event, uuid, params) {
        self.__appendMessages(self.testsOutput, params && params.messages);
        self.__onTestsOutputMessages(params && params.messages);
    });

    /**
     * Catch docs events
     */
    $rootScope.$on('developer.docs.output', function(event, uuid, params) {
        self.__appendMessages(self.docsOutput, params && params.messages);
    });

    /**
     * Catch firmware / Pico SDK console events
     */
    $rootScope.$on('developer.firmware.output', function(event, uuid, params) {
        self.__appendMessages(
            self.firmwareOutput,
            params && params.messages,
            self.FIRMWARE_OUTPUT_MAX_LINES
        );
    });

    /**
     * Catch Analyze (check_application) step progress
     */
    $rootScope.$on('developer.check.progress', function(event, uuid, params) {
        if (!params) {
            return;
        }
        self.checkProgress = {
            step: params.step || null,
            label: params.label || '',
            index: params.index || 0,
            total: params.total || 0,
            percent: typeof params.percent === 'number' ? params.percent : 0,
        };
    });

    /**
     * Catch application package build progress
     */
    $rootScope.$on('developer.build.progress', function(event, uuid, params) {
        if (!params) {
            return;
        }
        self.buildProgress = {
            step: params.step || null,
            label: params.label || '',
            percent: typeof params.percent === 'number' ? params.percent : 0,
            done: !!params.done,
            success: !!params.success,
            cancelled: !!params.cancelled,
            error: params.error || null,
        };
        if (!params.done) {
            return;
        }
        if (params.success) {
            self.markPackageReady(params.module || self.buildingModule, params.package);
        } else if (params.cancelled || params.error || params.success === false) {
            self.clearPackageReady();
        }
    });

    /**
     * Catch Pico SDK install/update step progress
     */
    $rootScope.$on('developer.pico.progress', function(event, uuid, params) {
        if (!params) {
            return;
        }
        self.picoProgress = {
            step: params.step || null,
            label: params.label || '',
            index: params.index || 0,
            total: params.total || 0,
            percent: typeof params.percent === 'number' ? params.percent : 0,
            done: !!params.done,
        };
    });

    self.picoSdkInfo = function() {
        return rpcService.sendCommand('pico_sdk_info', 'developer', {}, 30);
    };

    self.picoSdkInstall = function() {
        self.firmwareOutput.splice(0, self.firmwareOutput.length);
        self.picoProgress = {
            step: 'starting',
            label: 'Starting Pico SDK install…',
            index: 0,
            total: 4,
            percent: 0,
            done: false,
        };
        return rpcService.sendCommand('pico_sdk_install', 'developer', {});
    };

    self.picoSdkUpdate = function() {
        self.firmwareOutput.splice(0, self.firmwareOutput.length);
        self.picoProgress = {
            step: 'starting',
            label: 'Starting Pico SDK update…',
            index: 0,
            total: 4,
            percent: 0,
            done: false,
        };
        return rpcService.sendCommand('pico_sdk_update', 'developer', {});
    };

    self.picoSdkUninstall = function() {
        return rpcService.sendCommand('pico_sdk_uninstall', 'developer', {}, 60);
    };

    self.picoFirmwareStatus = function(moduleName) {
        return rpcService.sendCommand(
            'pico_firmware_status',
            'developer',
            {'module_name': moduleName},
            30
        );
    };

    self.picoFirmwareBuild = function(moduleName, firmware) {
        self.firmwareOutput.splice(0, self.firmwareOutput.length);
        const params = {'module_name': moduleName};
        if (firmware) {
            params.firmware = firmware;
        }
        return rpcService.sendCommand('pico_firmware_build', 'developer', params);
    };

    self.picoFirmwareFlash = function(moduleName, firmware) {
        return rpcService.sendCommand(
            'pico_firmware_flash',
            'developer',
            {'module_name': moduleName, 'firmware': firmware},
            60
        );
    };
}]);


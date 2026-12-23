const vscode = require('vscode');
const path = require('path');
const crypto = require('crypto');
const { execFile } = require('child_process');

const SUPPORTED_LANGUAGES = ['python', 'csharp', 'typescript', 'javascript', 'sql', 'go', 'rust'];
const INSTALL_COMMAND = 'pip install astrix-code';
const CLI_TIMEOUT_MS = 120000;

let diagnosticCollection;
let astrixOutputChannel;
let installCheck = null; // Promise<boolean>, resolved once per session

// ==========================================
// CLI RUNNER
// Arguments are passed as an array to execFile (no shell), so file paths and
// user input can never be interpreted as shell syntax.
// ==========================================
function getPythonPath() {
    const configured = vscode.workspace.getConfiguration('astrix').get('pythonPath', '').trim();
    if (configured) return configured;
    return process.platform === 'win32' ? 'python' : 'python3';
}

function getWorkspaceRoot() {
    const folders = vscode.workspace.workspaceFolders;
    return folders && folders.length > 0 ? folders[0].uri.fsPath : undefined;
}

function runAstrix(args, options = {}) {
    return new Promise((resolve) => {
        execFile(
            getPythonPath(),
            ['-m', 'astrix.cli.main', ...args],
            {
                cwd: options.cwd || getWorkspaceRoot(),
                timeout: CLI_TIMEOUT_MS,
                maxBuffer: 16 * 1024 * 1024,
                windowsHide: true,
                env: { ...process.env, PYTHONIOENCODING: 'utf-8' }
            },
            (error, stdout, stderr) => {
                resolve({
                    code: error ? (typeof error.code === 'number' ? error.code : -1) : 0,
                    spawnError: error && typeof error.code === 'string' ? error : null,
                    stdout: stdout || '',
                    stderr: stderr || ''
                });
            }
        );
    });
}

function checkInstallation() {
    if (!installCheck) {
        installCheck = new Promise((resolve) => {
            execFile(
                getPythonPath(),
                ['-c', 'import astrix.cli.main'],
                { timeout: 30000, windowsHide: true },
                (error) => resolve(!error)
            );
        });
    }
    return installCheck;
}

async function ensureInstalled() {
    if (await checkInstallation()) return true;
    installCheck = null; // re-check next time, the user may install in the meantime
    const copy = 'Copy install command';
    const settings = 'Set Python path';
    const choice = await vscode.window.showWarningMessage(
        `Astrix: the "astrix-code" Python package was not found for "${getPythonPath()}". ` +
        `Install it with "${INSTALL_COMMAND}" or point astrix.pythonPath to the right interpreter.`,
        copy,
        settings
    );
    if (choice === copy) {
        await vscode.env.clipboard.writeText(INSTALL_COMMAND);
    } else if (choice === settings) {
        vscode.commands.executeCommand('workbench.action.openSettings', 'astrix.pythonPath');
    }
    return false;
}

function logResult(title, result) {
    astrixOutputChannel.appendLine(`\n[Astrix] ${title}`);
    if (result.stdout) astrixOutputChannel.appendLine(result.stdout);
    if (result.stderr) astrixOutputChannel.appendLine(result.stderr);
    if (result.spawnError) astrixOutputChannel.appendLine(`Failed to start ${getPythonPath()}: ${result.spawnError.message}`);
}

// ==========================================
// CHECK + DIAGNOSTICS
// ==========================================
function parseCheckOutput(stdout, targetPath, isDirectory) {
    const byFile = new Map();
    let currentFile = null;

    for (const line of stdout.split(/\r?\n/)) {
        const fileMatch = line.match(/\[(?:✘|!)\] (.*?) \([A-Z]+\) →/);
        if (fileMatch) {
            const reported = fileMatch[1];
            currentFile = isDirectory ? path.resolve(targetPath, reported) : targetPath;
            if (!byFile.has(currentFile)) byFile.set(currentFile, []);
            continue;
        }
        if (/\[✔\]|\[🔒 PRO\]/.test(line)) {
            currentFile = null;
            continue;
        }

        const errorMatch = line.match(/Line (\d+):(\d+) \[(\w+)\] (.*)/);
        if (errorMatch && currentFile) {
            const lineNum = Math.max(0, parseInt(errorMatch[1], 10) - 1);
            const colNum = Math.max(0, parseInt(errorMatch[2], 10) - 1);
            const range = new vscode.Range(lineNum, colNum, lineNum, colNum + 10);
            const diag = new vscode.Diagnostic(range, errorMatch[4], vscode.DiagnosticSeverity.Error);
            diag.source = 'Astrix';
            diag.code = errorMatch[3];
            byFile.get(currentFile).push(diag);
        }
    }
    return byFile;
}

async function runAstrixCheckOnPath(targetPath, { interactive }) {
    if (!(await ensureInstalled())) return;

    let isDirectory = false;
    try {
        isDirectory = (await vscode.workspace.fs.stat(vscode.Uri.file(targetPath))).type === vscode.FileType.Directory;
    } catch (_) {
        return;
    }

    const result = await runAstrix(['check', targetPath]);
    if (result.spawnError) {
        logResult(`check ${targetPath}`, result);
        vscode.window.showErrorMessage(`Astrix: could not start "${getPythonPath()}". See the "Astrix AI Guard" output for details.`);
        return;
    }

    const byFile = parseCheckOutput(result.stdout, targetPath, isDirectory);

    // Replace diagnostics only for what was checked; keep results for other files.
    if (isDirectory) {
        diagnosticCollection.forEach((uri) => {
            if (uri.fsPath.startsWith(targetPath)) diagnosticCollection.delete(uri);
        });
    } else {
        diagnosticCollection.delete(vscode.Uri.file(targetPath));
    }
    for (const [file, diags] of byFile) {
        diagnosticCollection.set(vscode.Uri.file(file), diags);
    }

    if (!interactive) return;

    logResult(`check ${targetPath}`, result);
    if (result.code === 0) {
        vscode.window.showInformationMessage('Astrix Check: no errors found.');
    } else if (/\[🔒 PRO\]/.test(result.stdout)) {
        vscode.window.showWarningMessage('Astrix Check: some files (C#/SQL) were skipped because they need a license. See the output for details.');
        astrixOutputChannel.show(true);
    } else {
        vscode.window.showWarningMessage('Astrix Check: errors found. See the Problems panel.');
    }
}

// ==========================================
// SIDEBAR
// ==========================================
class AstrixSidebarProvider {
    constructor(extensionUri) {
        this._extensionUri = extensionUri;
    }

    resolveWebviewView(webviewView) {
        this._view = webviewView;
        webviewView.webview.options = { enableScripts: true, localResourceRoots: [] };
        webviewView.webview.html = this._getHtmlForWebview(webviewView.webview);

        const allowed = {
            checkWorkspace: 'astrix.checkWorkspace',
            auditPerformance: 'astrix.auditPerformance',
            undoSnapshot: 'astrix.undoSnapshot',
            showGraph: 'astrix.showGraph'
        };
        webviewView.webview.onDidReceiveMessage((data) => {
            const command = data && allowed[data.type];
            if (command) vscode.commands.executeCommand(command);
        });
    }

    _getHtmlForWebview(webview) {
        const nonce = crypto.randomBytes(16).toString('base64');
        return `<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src ${webview.cspSource} 'unsafe-inline'; script-src 'nonce-${nonce}';">
    <style>
        body { font-family: var(--vscode-font-family); font-size: var(--vscode-font-size); color: var(--vscode-foreground); padding: 8px; }
        p { color: var(--vscode-descriptionForeground); margin: 0 0 12px; }
        button { width: 100%; padding: 6px 10px; margin-bottom: 6px; text-align: left; cursor: pointer; border: 1px solid var(--vscode-button-border, transparent); border-radius: 2px;
                 background: var(--vscode-button-secondaryBackground); color: var(--vscode-button-secondaryForeground); }
        button:hover { background: var(--vscode-button-secondaryHoverBackground); }
        button.primary { background: var(--vscode-button-background); color: var(--vscode-button-foreground); }
        button.primary:hover { background: var(--vscode-button-hoverBackground); }
    </style>
</head>
<body>
    <p>Local syntax, scope and security checks for your workspace. Results appear in the Problems panel.</p>
    <button class="primary" data-cmd="checkWorkspace">Verify workspace</button>
    <button data-cmd="auditPerformance">Performance &amp; health audit</button>
    <button data-cmd="showGraph">Cross-file dependency graph</button>
    <button data-cmd="undoSnapshot">Undo last Astrix change</button>
    <script nonce="${nonce}">
        const vscode = acquireVsCodeApi();
        document.querySelectorAll('button[data-cmd]').forEach((b) =>
            b.addEventListener('click', () => vscode.postMessage({ type: b.dataset.cmd })));
    </script>
</body>
</html>`;
    }
}

// ==========================================
// ACTIVATION
// ==========================================
function activate(context) {
    diagnosticCollection = vscode.languages.createDiagnosticCollection('astrix');
    astrixOutputChannel = vscode.window.createOutputChannel('Astrix AI Guard');
    context.subscriptions.push(diagnosticCollection, astrixOutputChannel);

    // Experimental, off by default: fixed local snippets, not model-generated suggestions.
    context.subscriptions.push(vscode.languages.registerInlineCompletionItemProvider(SUPPORTED_LANGUAGES, {
        provideInlineCompletionItems(document, position) {
            if (!vscode.workspace.getConfiguration('astrix').get('enableInlineCompletion', false)) return;

            const linePrefix = document.lineAt(position.line).text.substring(0, position.character);
            const trimmed = linePrefix.trim();
            if (trimmed.length < 3) return;

            let suggestion = '';
            if (document.languageId === 'python') {
                if (trimmed === 'if __name__ ==') {
                    suggestion = " '__main__':\n    main()";
                }
            } else if (document.languageId === 'csharp') {
                if (trimmed.startsWith('public class ') && !trimmed.includes('{')) {
                    suggestion = '\n{\n}';
                }
            }
            if (!suggestion) return;
            return [new vscode.InlineCompletionItem(suggestion, new vscode.Range(position, position))];
        }
    }));

    context.subscriptions.push(
        vscode.commands.registerCommand('astrix.checkFile', () => {
            const editor = vscode.window.activeTextEditor;
            if (!editor || editor.document.uri.scheme !== 'file') {
                vscode.window.showInformationMessage('Astrix: open a saved file to verify it.');
                return;
            }
            return runAstrixCheckOnPath(editor.document.uri.fsPath, { interactive: true });
        }),

        vscode.commands.registerCommand('astrix.checkWorkspace', () => {
            const root = getWorkspaceRoot();
            if (!root) {
                vscode.window.showInformationMessage('Astrix: open a folder to verify the workspace.');
                return;
            }
            return vscode.window.withProgress(
                { location: vscode.ProgressLocation.Window, title: 'Astrix: verifying workspace' },
                () => runAstrixCheckOnPath(root, { interactive: true })
            );
        }),

        vscode.commands.registerCommand('astrix.selfHealSelection', () => {
            vscode.window.showInformationMessage(
                'Astrix: self-healing a selection is not available yet in the extension. ' +
                'Use "astrix synthesize" from the CLI in the meantime.'
            );
        }),

        vscode.commands.registerCommand('astrix.auditPerformance', async () => {
            if (!(await ensureInstalled())) return;
            const editor = vscode.window.activeTextEditor;
            const targetPath = editor && editor.document.uri.scheme === 'file' ? editor.document.uri.fsPath : getWorkspaceRoot();
            if (!targetPath) return;
            astrixOutputChannel.show(true);
            const result = await runAstrix(['audit', targetPath]);
            logResult(`audit ${targetPath}`, result);
        }),

        vscode.commands.registerCommand('astrix.undoSnapshot', async () => {
            if (!(await ensureInstalled())) return;
            const result = await runAstrix(['undo']);
            const text = (result.stdout || result.stderr).trim();
            if (result.code === 0) {
                vscode.window.showInformationMessage(text || 'Astrix: last change reverted.');
            } else {
                vscode.window.showWarningMessage(text || 'Astrix: no snapshot available to revert.');
            }
        }),

        vscode.commands.registerCommand('astrix.showGraph', async () => {
            if (!(await ensureInstalled())) return;
            const root = getWorkspaceRoot();
            if (!root) return;
            const editor = vscode.window.activeTextEditor;
            const args = ['graph', root];
            if (editor && editor.document.uri.scheme === 'file') args.push('--impact', editor.document.uri.fsPath);
            astrixOutputChannel.show(true);
            logResult('dependency graph', await runAstrix(args));
        }),

        vscode.commands.registerCommand('astrix.activateLicense', async () => {
            const key = await vscode.window.showInputBox({
                prompt: 'Enter your Astrix AI license key',
                placeHolder: 'ASTRIX-PRO-20271017-XXXX-XXXX',
                ignoreFocusOut: true,
                validateInput: (v) => (/^[A-Za-z0-9-]*$/.test(v.trim()) ? undefined : 'Only letters, digits and dashes are allowed.')
            });
            if (!key || !key.trim()) return;
            if (!(await ensureInstalled())) return;

            const result = await runAstrix(['license', 'activate', key.trim()]);
            if (result.code !== 0) {
                logResult('license activate', result);
                vscode.window.showErrorMessage('Astrix: license activation failed. See the "Astrix AI Guard" output for details.');
            } else {
                vscode.window.showInformationMessage('Astrix: license activated.');
            }
        }),

        vscode.window.registerWebviewViewProvider('astrix.sidebarView', new AstrixSidebarProvider(context.extensionUri)),

        vscode.workspace.onDidSaveTextDocument((doc) => {
            if (doc.uri.scheme !== 'file' || !SUPPORTED_LANGUAGES.includes(doc.languageId)) return;
            if (!vscode.workspace.getConfiguration('astrix').get('checkOnSave', true)) return;
            runAstrixCheckOnPath(doc.uri.fsPath, { interactive: false });
        }),

        vscode.workspace.onDidChangeConfiguration((e) => {
            if (e.affectsConfiguration('astrix.pythonPath')) installCheck = null;
        })
    );
}

function deactivate() {
    if (diagnosticCollection) diagnosticCollection.clear();
}

module.exports = {
    activate,
    deactivate,
    // exported for tests
    _parseCheckOutput: parseCheckOutput
};

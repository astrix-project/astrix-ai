const vscode = require('vscode');
const { exec } = require('child_process');

let diagnosticCollection;

function activate(context) {
    diagnosticCollection = vscode.languages.createDiagnosticCollection('astrix');
    context.subscriptions.push(diagnosticCollection);

    // Command 1: astrix.checkFile
    let checkFileCmd = vscode.commands.registerCommand('astrix.checkFile', function () {
        const editor = vscode.window.activeTextEditor;
        if (!editor) return;
        const filePath = editor.document.uri.fsPath;
        runAstrixCheckOnPath(filePath);
    });

    // Command 2: astrix.checkWorkspace
    let checkWorkspaceCmd = vscode.commands.registerCommand('astrix.checkWorkspace', function () {
        const workspaceFolders = vscode.workspace.workspaceFolders;
        if (!workspaceFolders) return;
        const folderPath = workspaceFolders[0].uri.fsPath;
        runAstrixCheckOnPath(folderPath);
    });

    // Auto check on save
    context.subscriptions.push(
        vscode.workspace.onDidSaveTextDocument((doc) => {
            runAstrixCheckOnPath(doc.uri.fsPath);
        })
    );

    context.subscriptions.push(checkFileCmd, checkWorkspaceCmd);
    vscode.window.showInformationLightbulb && vscode.window.showInformationMessage('Astrix AI Local Deterministic Engine Activated!');
}

function runAstrixCheckOnPath(targetPath) {
    diagnosticCollection.clear();
    const cmd = `python -m astrix.cli.main check "${targetPath}"`;

    exec(cmd, (error, stdout, stderr) => {
        const diagnostics = [];
        const lines = stdout.split('\n');
        
        let currentFileUri = null;

        lines.forEach((line) => {
            const errorMatch = line.match(/Line (\d+):(\d+) \[(\w+)\] (.*)/);
            if (errorMatch && currentFileUri) {
                const lineNum = parseInt(errorMatch[1], 10) - 1;
                const colNum = parseInt(errorMatch[2], 10) - 1;
                const code = errorMatch[3];
                const message = errorMatch[4];

                const range = new vscode.Range(lineNum, colNum, lineNum, colNum + 10);
                const diag = new vscode.Diagnostic(range, `[Astrix ${code}] ${message}`, vscode.DiagnosticSeverity.Error);
                diagnostics.push(diag);
            }

            const fileMatch = line.match(/\[✘\] (.*?) \(/);
            if (fileMatch) {
                currentFileUri = vscode.Uri.file(fileMatch[1]);
            }
        });

        if (currentFileUri && diagnostics.length > 0) {
            diagnosticCollection.set(currentFileUri, diagnostics);
        }

        if (error) {
            vscode.window.showWarningMessage('Astrix Check: Local compiler error(s) detected.');
        } else {
            vscode.window.showInformationMessage('Astrix Check: 100% Verified Clean Code.');
        }
    });
}

function deactivate() {
    if (diagnosticCollection) diagnosticCollection.clear();
}

module.exports = {
    activate,
    deactivate
};

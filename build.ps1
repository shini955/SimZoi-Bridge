$ErrorActionPreference = "Stop"
$compiler = "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
& $compiler /nologo /target:winexe "/out:$PSScriptRoot\SimZoi Bridge.exe" /reference:System.Windows.Forms.dll /reference:System.Drawing.dll /reference:System.Web.Extensions.dll "$PSScriptRoot\Janela.cs" "$PSScriptRoot\ClipNames.cs"
if ($LASTEXITCODE -ne 0) { throw "Build failed." }

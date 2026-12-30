$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$payload=Join-Path $env:TEMP ("Crafter-"+[guid]::NewGuid()+".zip")
Compress-Archive -Path crafter.py,engine.py,editors.py,studio.py,voice.py,scene.py,bridge.jsx,LICENSE,README.md,requirements.txt -DestinationPath $payload
& "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:winexe /platform:x64 /out:CrafterSetup.exe /r:System.IO.Compression.dll /r:System.IO.Compression.FileSystem.dll /r:Microsoft.CSharp.dll "/resource:$payload,Studio.zip" Setup.cs
if ($LASTEXITCODE) {throw "Setup compilation failed."}
Remove-Item -LiteralPath $payload

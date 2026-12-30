$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$sdk=if($env:ANDROID_HOME){$env:ANDROID_HOME}else{"$env:LOCALAPPDATA\Android\Sdk"}
$tools="$sdk\build-tools\35.0.0"
$jar="$sdk\platforms\android-35\android.jar"
$work=Join-Path $env:TEMP ("crafter-build-"+[guid]::NewGuid())
New-Item -ItemType Directory -Path "$work\res\drawable","$work\classes","$work\dex" | Out-Null
New-Item -ItemType Directory -Path "$work\res\xml","$work\res\values" | Out-Null
Copy-Item live_access.xml "$work\res\xml"
Copy-Item live_strings.xml "$work\res\values"
foreach($file in @('LiveAssist.java','LiveCommands.java')){
    [IO.File]::WriteAllText("$work\$file",[IO.File]::ReadAllText("$PWD\$file"),[Text.UTF8Encoding]::new($false))
}
Copy-Item crafter_icon.xml "$work\res\drawable"
[IO.File]::WriteAllText("$work\MainActivity.java",[IO.File]::ReadAllText("$PWD\MainActivity.java"),[Text.UTF8Encoding]::new($false))
function Invoke-Checked($app,[string[]]$params){
    & $app @params
    if ($LASTEXITCODE -ne 0){throw "$app failed with exit code $LASTEXITCODE"}
}
Invoke-Checked javac @('-encoding','UTF-8','-source','8','-target','8','-classpath',$jar,'-d',"$work\classes","$work\MainActivity.java","$work\LiveAssist.java","$work\LiveCommands.java")
Invoke-Checked jar @('cf',"$work\app.jar",'-C',"$work\classes",'.')
Invoke-Checked "$tools\d8.bat" @('--min-api','29','--lib',$jar,'--output',"$work\dex","$work\app.jar")
Invoke-Checked "$tools\aapt.exe" @('package','-f','-M',"$PWD\AndroidManifest.xml",'-I',$jar,'-S',"$work\res",'-F',"$work\base.apk")
Invoke-Checked jar @('uf',"$work\base.apk",'-C',"$work\dex",'classes.dex')
Invoke-Checked "$tools\zipalign.exe" @('-f','4',"$work\base.apk","$work\aligned.apk")
$key=$env:CRAFTER_KEYSTORE
if (!$key -or !$env:CRAFTER_STORE_PASS) { throw 'Set CRAFTER_KEYSTORE and CRAFTER_STORE_PASS to your private signing key path and password.' }
Invoke-Checked "$tools\apksigner.bat" @('sign','--ks',$key,'--ks-pass','env:CRAFTER_STORE_PASS','--out',"$PWD\Crafter.apk","$work\aligned.apk")
Invoke-Checked "$tools\apksigner.bat" @('verify','--verbose',"$PWD\Crafter.apk")
Invoke-Checked "$tools\aapt.exe" @('dump','badging',"$PWD\Crafter.apk")

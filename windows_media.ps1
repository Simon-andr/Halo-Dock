$ErrorActionPreference = 'Stop'
$OutputEncoding = New-Object System.Text.UTF8Encoding($false)
[Console]::OutputEncoding = $OutputEncoding
[Console]::InputEncoding = $OutputEncoding

function Send-Result($value) {
    [Console]::WriteLine(($value | ConvertTo-Json -Compress -Depth 4))
}

try {
    Add-Type -AssemblyName System.Runtime.WindowsRuntime
    $null = [Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager, Windows.Media.Control, ContentType=WindowsRuntime]
    $null = [Windows.Media.Control.GlobalSystemMediaTransportControlsSessionMediaProperties, Windows.Media.Control, ContentType=WindowsRuntime]
    $asTask = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
        $_.Name -eq 'AsTask' -and $_.IsGenericMethod -and
        $_.GetGenericArguments().Count -eq 1 -and $_.GetParameters().Count -eq 1 -and
        $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
    } | Select-Object -First 1
    function Await-Result($operation, [Type]$resultType) {
        $task = $asTask.MakeGenericMethod($resultType).Invoke($null, @($operation))
        return $task.GetAwaiter().GetResult()
    }
    $manager = Await-Result ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager]::RequestAsync()) ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager])
    while ($true) {
        $session = $manager.GetCurrentSession()
        if ($null -eq $session -or [int]$session.GetPlaybackInfo().PlaybackStatus -ne 4) {
            foreach ($candidate in $manager.GetSessions()) {
                try {
                    if ([int]$candidate.GetPlaybackInfo().PlaybackStatus -eq 4) {
                        $session = $candidate
                        break
                    }
                } catch {}
            }
        }
        try {
            if ($session) {
                $props = Await-Result ($session.TryGetMediaPropertiesAsync()) ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionMediaProperties])
                Send-Result @{
                    title = [string]$props.Title
                    artist = [string]$props.Artist
                    playing = ([int]$session.GetPlaybackInfo().PlaybackStatus -eq 4)
                    playback = [int]$session.GetPlaybackInfo().PlaybackStatus
                    source = [string]$session.SourceAppUserModelId
                }
            } else {
                Send-Result @{ title = ''; artist = ''; playing = $false; playback = 0; source = '' }
            }
        } catch {
            Send-Result @{ error = $_.Exception.Message }
        }
        if ($haloProbe) { break }
        Start-Sleep -Milliseconds 1000
    }
} catch {
    Send-Result @{ error = $_.Exception.Message }
}

param([switch]$CheckOnly, [switch]$CpuOnly)

$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    if (-not $env:PROMISE_KEEPER_OLLAMA_MODEL) {
        $env:PROMISE_KEEPER_OLLAMA_MODEL = 'qwen2.5:1.5b'
    }
    $startLocal = $CpuOnly -or -not $env:PROMISE_KEEPER_OLLAMA_URL
    if ($CpuOnly) {
        $env:PROMISE_KEEPER_OLLAMA_URL = 'http://127.0.0.1:11435'
        $env:CUDA_VISIBLE_DEVICES = '-1'
        $env:GGML_VK_VISIBLE_DEVICES = '-1'
        $env:OLLAMA_VULKAN = '0'
    } elseif (-not $env:PROMISE_KEEPER_OLLAMA_URL) {
        $env:PROMISE_KEEPER_OLLAMA_URL = 'http://127.0.0.1:11434'
    }
    if ($startLocal) {
        $runtime = Join-Path $PSScriptRoot 'data/tools/ollama/ollama.exe'
        if ($CpuOnly -and (Test-Path -LiteralPath (Join-Path $PSScriptRoot 'data/tools/ollama-cpu/ollama.exe'))) {
            $runtime = Join-Path $PSScriptRoot 'data/tools/ollama-cpu/ollama.exe'
        }
        try {
            Invoke-RestMethod -Uri "$env:PROMISE_KEEPER_OLLAMA_URL/api/version" -TimeoutSec 2 | Out-Null
        } catch {
            if (-not (Test-Path -LiteralPath $runtime)) {
                $installedRuntime = Get-Command 'ollama.exe' -CommandType Application -ErrorAction SilentlyContinue
                if (-not $installedRuntime) { throw 'Install Ollama or start your configured local model service before running this command.' }
                $runtime = $installedRuntime.Source
            }
            $env:OLLAMA_HOST = ([Uri]$env:PROMISE_KEEPER_OLLAMA_URL).Authority
            $env:OLLAMA_NO_CLOUD = '1'
            $projectModels = Join-Path $PSScriptRoot 'data/tools/ollama/models'
            if (-not $env:OLLAMA_MODELS -and (Test-Path -LiteralPath $projectModels)) {
                $env:OLLAMA_MODELS = $projectModels
            }
            $server = Start-Process -FilePath $runtime -ArgumentList 'serve' -WindowStyle Hidden -PassThru
            $deadline = [DateTime]::UtcNow.AddSeconds(15)
            do {
                try {
                    Invoke-RestMethod -Uri "$env:PROMISE_KEEPER_OLLAMA_URL/api/version" -TimeoutSec 2 | Out-Null
                    break
                } catch {
                    if ($server.HasExited -or [DateTime]::UtcNow -ge $deadline) {
                        throw "Ollama did not become ready at $env:PROMISE_KEEPER_OLLAMA_URL."
                    }
                    Start-Sleep -Milliseconds 500
                }
            } while ($true)
        }
    }
    if ($CheckOnly) {
        & '.\.venv\Scripts\python.exe' check_commitment_setup.py
        exit $LASTEXITCODE
    }
    & '.\.venv\Scripts\python.exe' -m uvicorn app.main:app --host 127.0.0.1
    exit $LASTEXITCODE
} finally {
    Pop-Location
}

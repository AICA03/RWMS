# ncloud weld-gpu 의 실험 결과를 이 PC로 가져온다 — GIST fetch_results.ps1 과 같은 구조.
# 가중치(*.pt)와 Intel 원본이 들어간 미리보기 이미지는 가져오지 않는다 (BR-01).
# -Stop 을 주면 회수가 성공한 뒤 서버를 끈다 (켜둔 채 방치 금지 — 시간당 5,501원).
#
# 사용: powershell -File scripts\ncloud\ncloud_fetch.ps1 [-Remote /data/kdh/field_cls/runs_cls] [-Stop]

param(
    [string]$Remote = "/data/kdh/field_cls/runs_cls",
    [switch]$Stop
)
$ErrorActionPreference = "Stop"
$local = Join-Path (Split-Path (Split-Path $PSScriptRoot -Parent) -Parent) "outputs\ncloud"  # ml/outputs/ncloud
$server = "root@203.0.113.20"

New-Item -ItemType Directory -Force $local | Out-Null

$pack = @"
cd $Remote
find . -type f \( -name train_runs.json -o -name metrics.json -o -name misclassified.json -o -name preds.csv \
     -o -name 'confusion_matrix.*' -o -name pr_curves.png -o -name results.csv -o -name results.png \) \
     -not -path '*/weights/*' > /tmp/kdh_result_files.txt
tar -czf /tmp/kdh_results.tgz -T /tmp/kdh_result_files.txt
echo "묶은 파일 수: `$(wc -l < /tmp/kdh_result_files.txt)"
du -h /tmp/kdh_results.tgz | cut -f1
"@
$b64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(($pack -replace "`r`n", "`n")))
ssh -o BatchMode=yes $server "echo $b64 | base64 -d | bash"
if ($LASTEXITCODE -ne 0) { throw "원격 묶기 실패 — 서버는 끄지 않았다" }

scp "${server}:/tmp/kdh_results.tgz" "$env:TEMP\kdh_results.tgz"
if ($LASTEXITCODE -ne 0) { throw "scp 실패 — 서버는 끄지 않았다" }
tar -xzf "$env:TEMP\kdh_results.tgz" -C $local
Write-Output "받은 위치: $local"
Get-ChildItem $local -Recurse -Filter metrics.json | ForEach-Object { $_.FullName.Replace($local, "") }

if ($Stop) {
    Push-Location $PSScriptRoot
    uv run ncloud_gpu.py stop
    Pop-Location
}

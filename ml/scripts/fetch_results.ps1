# 서버의 실험 결과를 이 PC로 가져온다.
# 가중치(*.pt)와 Intel 원본이 들어간 미리보기 이미지는 가져오지 않는다 (BR-01).
#
# 사용: powershell -File scripts\fetch_results.ps1

$ErrorActionPreference = "Stop"
$local = Join-Path (Split-Path $PSScriptRoot -Parent) "outputs"  # ml/outputs
$remote = "root@203.0.113.30"
$port = "32302"

New-Item -ItemType Directory -Force $local | Out-Null

$pack = @'
cd /data/runs/fp_output
find . -type f \( -name train_runs.json -o -name metrics.json -o -name misclassified.json \
     -o -name 'confusion_matrix.*' -o -name pr_curves.png -o -name results.csv -o -name results.png \) \
     -not -path '*/weights/*' > /tmp/result_files.txt
tar -czf /tmp/results.tgz -T /tmp/result_files.txt
echo "묶은 파일 수: $(wc -l < /tmp/result_files.txt)"
du -h /tmp/results.tgz | cut -f1
'@
$b64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(($pack -replace "`r`n", "`n")))
ssh -o BatchMode=yes -p $port $remote "echo $b64 | base64 -d | bash"

scp -P $port "${remote}:/tmp/results.tgz" "$env:TEMP\results.tgz"
tar -xzf "$env:TEMP\results.tgz" -C $local
Write-Output "받은 위치: $local"
Get-ChildItem $local -Recurse -Filter metrics.json | ForEach-Object { $_.FullName.Replace($local, "") }

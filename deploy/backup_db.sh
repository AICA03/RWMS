#!/usr/bin/env bash
# 매일 DB 백업 (11-23). 서버의 cron 이 부른다 — deploy/README.md 7절.
#
# ~/backup/daily_<UTC 날짜>.dump (pg_dump -Fc) 를 남기고, KEEP_DAYS 일 넘은 daily_ 파일만 지운다.
# 작업 전에 손으로 뜬 백업(pre_* · rwms_before_* 등)은 건드리지 않는다.
# 되살리기: sudo docker compose exec -T db sh -c 'pg_restore --clean -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < 파일
set -euo pipefail

DIR="${BACKUP_DIR:-$HOME/backup}"
KEEP_DAYS="${KEEP_DAYS:-14}"

cd "$(dirname "$0")"
mkdir -p "$DIR"
umask 077
out="$DIR/daily_$(date -u +%Y%m%d).dump"

sudo docker compose exec -T db sh -c 'pg_dump -Fc -U "$POSTGRES_USER" "$POSTGRES_DB"' > "$out.tmp"
[ -s "$out.tmp" ] || { echo "$(date -u +%FT%TZ) FAIL 빈 백업" >&2; rm -f "$out.tmp"; exit 1; }
mv "$out.tmp" "$out"

find "$DIR" -maxdepth 1 -name 'daily_*.dump' -mtime +"$KEEP_DAYS" -delete
echo "$(date -u +%FT%TZ) ok $(stat -c %s "$out") bytes $out"

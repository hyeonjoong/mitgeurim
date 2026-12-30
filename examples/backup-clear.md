우리 웹앱의 PostgreSQL 데이터베이스를 백업하는 셸 스크립트 `scripts/backup.sh`를 추가해 줘.
- pg_dump의 custom 형식(-Fc)으로 데이터베이스 전체를 받아 `/var/backups/webapp/`에 `webapp-YYYYMMDD-HHMM.dump`로 저장한다.
- 매일 새벽 3시에 cron으로 실행한다. cron 줄은 `scripts/backup.cron` 파일에 둔다. 앱 코드와 화면은 건드리지 않는다.
- 14일이 지난 백업은 지운다. 단, 새 백업이 성공한 뒤에만 지운다.
- 접속 정보는 환경 변수 DATABASE_URL에서 읽는다. 암호화와 외부 저장소 업로드는 하지 않는다.
- 실패하면 표준 오류에 이유를 쓰고 종료 코드 1로 끝낸다. 메일이나 슬랙 알림은 보내지 않는다.
- 확인: `pg_restore --list`가 새 파일을 읽을 수 있어야 완료다. 복원 스크립트는 만들지 않는다.

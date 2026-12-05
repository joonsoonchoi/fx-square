# 환율스퀘어

USD/KRW = USD/X × X/KRW 아이디어를 8개 통화(USD, KRW, EUR, JPY, GBP, CNY, AUD, MXN)의
**통화 강도**로 일반화한 대시보드입니다.

- 대시보드: https://joonsoonchoi.github.io/fx-square/
- 업데이트: 매일 23:45 UTC(=08:45 KST)에 GitHub Actions가 ECB 기준환율을 받아 `docs/data.js`를 갱신 (보통 9시 전후 완료)
- 비용: 없음 (GitHub Actions + Pages 무료 기능)

## 구성

| 파일 | 역할 |
|---|---|
| `update.py` | ECB 기준환율 → 통화 강도 계산 → `docs/data.js`, `docs/data.json` (표준 라이브러리만 사용) |
| `docs/index.html` | 대시보드 (외부 라이브러리 없음) |
| `.github/workflows/update.yml` | 매일 예약 실행 + Actions 탭의 수동 실행 버튼 |

## 참고
- ECB는 유럽 시간 오후 4시쯤 발표하므로 아침 9시 화면은 **전 영업일 기준**입니다. 유럽 공휴일·주말에는 새 데이터가 없습니다.
- 지금 바로 갱신하려면 Actions → `매일 환율 업데이트` → `Run workflow`.
- 시간을 바꾸려면 `update.yml`의 `cron` 값을 수정 (UTC 기준, 한국시간 − 9시간).

## 다음 단계 (아직 미구현)
- 정책금리 차(캐리) 패널
- 추세·모멘텀·캐리 규칙 백테스트

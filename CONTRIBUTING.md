# 협업 규칙

## 브랜치
- `main`: 항상 실행 가능한 상태. 직접 push 금지, PR로만 병합
- 기능 브랜치 이름: `종류/내용`
  - SW: `feature/control-core`, `feature/state-machine`, `feature/interlock`, `feature/hmi`, `feature/vision-tab`, `feature/yield-tab`, `feature/firmware-sil`
  - HW: `hw/cad-remodel`, `hw/drawings`, `hw/wiring`, `hw/bom`
  - 문서: `docs/report`, `docs/readme`
  - 수정: `fix/이슈번호-내용` (예: `fix/12-pi-divergence`)

## Pull Request
- PR 하나 = 기능 하나
- **상대 팀원 1명 승인 후 병합** (최인수 PR → 고민수 리뷰, 고민수 PR → 최인수 리뷰)
- 병합 방식: Squash and merge
- 병합 후 기능 브랜치 삭제

## 커밋 메시지
`종류: 내용` 형식
- `feat:` 새 기능 · `fix:` 버그 수정 · `refactor:` 구조 개선
- `docs:` 문서 · `hw:` 도면·CAD · `test:` 테스트
- 예: `feat: 과하중 인터록 추가 (50 N 초과 시 Z축 정지)`

## Issue
- 문제가 생기면 바로 Issue 등록 → 해결하면 PR 본문에 `Closes #번호`
- 라벨: `sw` `hw` `troubleshooting` `bug` `docs` `enhancement`

## 대용량 파일
- GitHub는 50 MB 이상 파일에 경고, 100 MB 초과 파일은 거부
- CAD(STEP·SLDPRT 등)는 Git LFS로 관리 (`.gitattributes` 참고)
- 시뮬레이션 영상은 GitHub Release 첨부 파일로 올리고 README에 링크

"""docs/troubleshooting.md 의 T01–T16 을 GitHub Issue 로 올리고, 해결된 상태(Closed)로 닫는다.

준비 (한 번만):  GitHub CLI 설치 후 로그인
    winget install --id GitHub.cli        (설치 뒤 Git Bash 를 새로 열기)
    gh auth login                         (GitHub.com → HTTPS → Login with a web browser)

실행 (저장소 최상위 폴더):
    python tools/create_issues.py --dry-run   # 올릴 내용만 확인
    python tools/create_issues.py             # 실제로 올리기

이미 같은 제목의 Issue 가 있으면 건너뛰므로 여러 번 실행해도 중복되지 않는다.
"""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "troubleshooting.md"
GROUP = {range(1, 6): "중간고사 설계 단계", range(6, 9): "기말 SW 개발", range(9, 16): "기말 SIL 통합", range(16, 30): "코드 동결 점검"}


def parse():
    text = DOC.read_text(encoding="utf-8")
    items = []
    for m in re.finditer(r"^## (T\d\d) · (.+?)\n(.*?)(?=^## T\d\d · |\Z)", text, re.S | re.M):
        tid, title, body = m.group(1), m.group(2).strip(), m.group(3).strip()
        label = re.search(r"^- 라벨: (\w+)", body, re.M).group(1)
        body = re.sub(r"^- 라벨: \w+\n", "", body, flags=re.M)
        n = int(tid[1:])
        group = next(g for r, g in GROUP.items() if n in r)
        body = (f"**{group}** · 전체 목록: [docs/troubleshooting.md]({{REPO}}/blob/main/docs/troubleshooting.md)\n\n"
                + body.replace("- 증상:", "- **증상**:").replace("- 원인:", "- **원인**:")
                      .replace("- 해결:", "- **해결**:").replace("- 결과:", "- **결과**:").replace("- 확인:", "- **확인**:"))
        items.append({"id": tid, "title": f"[{tid}] {title}", "label": label, "body": body})
    return items


def gh(*args):
    r = subprocess.run(["gh", *args], capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        sys.exit(f"gh {' '.join(args[:2])} 실패:\n{r.stderr.strip()}")
    return r.stdout.strip()


def main():
    dry = "--dry-run" in sys.argv
    items = parse()
    if len(items) < 16:
        sys.exit(f"{len(items)}건만 읽힘 — docs/troubleshooting.md 의 '## Txx · 제목' 형식을 확인")
    if dry:
        for it in items:
            print(f"{it['title']}   [troubleshooting, {it['label']}]")
        print(f"\n총 {len(items)}건 (dry-run: 아무것도 올리지 않음)")
        return

    gh("auth", "status")
    repo = gh("repo", "view", "--json", "url", "-q", ".url")
    existing = {i["title"] for i in json.loads(gh("issue", "list", "--state", "all", "--limit", "200", "--json", "title"))}
    for it in items:
        if it["title"] in existing:
            print(f"건너뜀 (이미 있음): {it['title']}")
            continue
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as f:
            f.write(it["body"].replace("{REPO}", repo))
        url = gh("issue", "create", "--title", it["title"], "--body-file", f.name,
                 "--label", "troubleshooting", "--label", it["label"])
        Path(f.name).unlink()
        gh("issue", "close", url, "--reason", "completed", "--comment", "해결 완료 — 위 '해결 · 결과 · 확인' 참고")
        print(f"올림 + 닫음: {it['title']}  {url}")
    print("\n완료. Issues 탭 → 'Closed' 에서 확인")


if __name__ == "__main__":
    main()

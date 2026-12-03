"""배포용 HMI 실행 진입점 (PyInstaller 가 이 파일로 CuHybridBonder_HMI.exe 를 만든다).

개발 중에는 그대로  python -m software.hmi.main  을 쓰면 된다.
"""
import os
import sys

if getattr(sys, "frozen", False):
    # exe 로 실행: 공정 로그는 exe 옆 logs 폴더에 저장
    os.chdir(os.path.dirname(sys.executable))
    root = sys._MEIPASS
else:
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    sys.path.insert(0, root)

# HW 파라미터가 빠지면 플랜트가 조용히 기본값으로 돌아가므로, 배포본에서는 반드시 확인
_HW = os.path.join(root, "hardware", "specs", "hw_params.json")
if not os.path.exists(_HW):
    raise SystemExit(f"hw_params.json 없음: {_HW}")

from software.hmi.main import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())

# yll-code

Cloudflare Workers에서 제공하는 YLL Git 기록의 읽기 전용 아카이브다. 빌드에서 선택한 커밋과 그 조상의 Git 객체를 사용한다. 학교 보고서·발표 자료는 과거 개정판에서도 파일 목록과 다운로드에서 제외한다. 초기 공개 스냅샷은 `a28330342e34ed30cb0082c5e8e6080be7517bba`였다.

## 공개 주소

2026-12-04(한국 시간)에 인증 정보 없이 두 주소에 접속을 확인했다.

- 공개 코드 저장소와 Git 복제 경로는 GitHub다. 기본 브랜치 `main`은 확인 당시 `a283303`을 가리켰다. [YLL GitHub](https://github.com/Protocol314/YLL)
- 공개 커밋 열람과 파일 다운로드는 Workers 사이트에서 제공한다. 확인 당시 `e09147a`까지 22개 커밋이 표시됐고, 최신 커밋의 `README.md` 다운로드가 해당 Git 객체와 일치했다. [YLL Workers 아카이브](https://yll-code.jtech-co.workers.dev/)

## 갱신 및 배포

이 프로젝트 폴더에서 실행한다. Node.js와 Python, Git 및 Cloudflare Wrangler 인증이 필요하다.

```powershell
cd yll-code
npm ci
npm run snapshot
node --test test/worker.test.js
npm run dev
```

스냅샷은 기본적으로 로컬 `origin/main`을 사용한다. 다른 커밋이 필요할 때는 `python scripts/build_snapshot.py --ref <커밋>`을 명시하고, 공개할 내용과 참조를 확인한 후 `npm run deploy`를 실행한다. 생성 데이터는 `public/data/`에 보관하며 Git에는 추가하지 않는다. 이 작업은 로컬 작업물이나 기존 Git 이력을 변경하지 않는다. Worker는 자동으로 Git을 동기화하지 않으므로 새로운 커밋을 표시하려면 스냅샷을 다시 만들고 재배포해야 한다.

텍스트 파일은 언어별 기본 문법 강조와 전체 내용 복사를 지원한다. 대용량 파일은 페이지로 나눠 표시하며 다운로드는 원래 바이트를 보존한다. 바이너리 파일은 다운로드로 제공된다. 커밋의 메시지, 작성자, 시각, 변경 파일 및 해당 시점 파일을 볼 수 있다. 게시물은 과거 GitHub 공개 저장소의 코드와 커밋에서 추출된 공개 데이터다.

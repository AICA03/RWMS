# BR-01 데이터 경계 — 결정 메모

*2026-09-22 · 작성 김광수 · 상태: **스크럼 결정 대기***

---

## 왜 지금 정해야 하나

**막고 있는 것이 넷이다.**

| 막힌 것 | 상태 |
|---|---|
| **S-03 사진 표시** | Intel 원본 이미지를 로그인 화면에 띄워도 되는지 정해지지 않았다. 이게 안 정해지면 S-03을 못 만든다 |
| GIST GPU 서버 | **이미 사본이 올라가 있고 실험이 그 위에서 돌고 있다** (203.0.113.30) |
| Colab | 9/16부터 드라이브에 올려 학습했다 |
| ncloud GPU | 쿼터 승인이 났는데 데이터 전송 단계에서 멈춰 있다 |

9/18에 `PROJECT_CONTEXT.md`가 이 충돌을 올려뒀고 아직 답이 없다.

---

## 지금까지 무엇이 문제였나 — 팀이 라이선스 원문을 안 봤다

BR-01이 두 문서에서 서로 다르다.

| 출처 | 문구 |
|---|---|
| v2.3 정본 | 공개 저장소·공개 URL에 **재배포하지 않는다.** 통제된 비공개 스토리지 복제는 **허용**. 상업적 사용 금지 |
| `REQUIREMENTS_v2.md` BR-01 | **git·클라우드 등 외부에 올리지 않는다.** 연구 목적 한정 라이선스이며 한 번 유출되면 회수할 수 없다 |
| `A-8` 제약 | 재배포·외부 업로드 **금지** |
| `NFR-07` (M) | Intel 데이터 외부 전송·재배포 **0건** |

**둘 다 팀이 쓴 의역이다.** 어느 쪽이 라이선스에 맞는지 아무도 대조하지 않았다.

**원문이 저장소 안에 있었다** — `intel_weld_full/raid/intel_robotic_welding_dataset/LICENSE.txt`
(같은 내용이 `intel_weld_meta/README.md`에도 있다).

---

## 라이선스 원문이 실제로 말하는 것

> **2. License.** Intel grants to You, a limited, non-transferable,
> non-sublicensable, non-exclusive, worldwide, royalty-free, license under
> Intel's copyrights in the Material, **to use, reproduce, display, and
> distribute the Material solely for research purposes.**
>
> **2.1 Restrictions.** Except as authorized above, You will not:
> (a) use Material in any other way; (b) reverse engineer, decompile, or
> disassemble the Material, or (c) use Material to violate or aid in the
> violation of any international human right.

허용되는 행위가 네 개로 **명시**돼 있다.

| 행위 | 라이선스 | 우리 쪽 해당 |
|---|---|---|
| `use` | ✅ 허용 | 학습·평가 |
| `reproduce` | ✅ 허용 | **GPU 서버·클라우드 복제** |
| `display` | ✅ 허용 | **화면에 사진 표시** |
| `distribute` | ✅ 허용 | 배포 |

**단 하나의 조건이 전부에 걸린다 — `solely for research purposes`.**

금지는 셋뿐이다. 연구 목적 외 사용 / 역공학 / 인권 침해.

### 그래서 사실관계는 이렇다

**팀의 BR-01 두 버전은 둘 다 라이선스보다 엄격하다.** 특히
`REQUIREMENTS_v2`의 "git·클라우드 등 외부에 올리지 않는다"는
**라이선스가 요구하지 않는 제약**이다. `reproduce`와 `distribute`가 명시적으로
허용돼 있다.

→ **이것은 "법적으로 되는가"의 문제가 아니라 "팀 정책을 어디까지 좁힐
것인가"의 문제다.** 그러면 결정이 훨씬 쉬워진다.

---

## 선택지

### A. 라이선스에 맞춘다 — 연구 목적이면 허용

| | |
|---|---|
| 규칙 | "연구 목적에 한해 사용·복제·표시·배포한다. **상업적 사용과 연구 외 용도를 금지한다**" |
| 풀리는 것 | GIST ✅ · Colab ✅ · ncloud ✅ · **S-03 사진 표시 ✅** |
| 대가 | 공개 URL에 올리면 **받는 사람이 연구 목적으로 쓰는지 통제할 수 없다.** 그 지점만 따로 막아야 한다 |

### B. 가장 좁게 — 외부 업로드 전면 금지

| | |
|---|---|
| 규칙 | `REQUIREMENTS_v2` 문구 유지 |
| 대가 | **GIST 사본을 지우고 Colab을 중단해야 한다.** 그러면 **지금까지의 실험 100여 회가 전부 규칙 위반 상태로 기록된다.** 팀 로컬 GPU는 1650 Ti 4GB뿐이라 **학습을 이어갈 수단이 없다** |
| 판단 | **권장하지 않는다.** 라이선스가 요구하지 않는 제약 때문에 프로젝트가 멈춘다 |

### C. 갈라서 — 학습은 넓게, 노출은 좁게

| | |
|---|---|
| 규칙 | 접근이 통제된 연산 환경 복제는 허용. **공개 URL 노출은 금지** |
| 풀리는 것 | GIST ✅ · Colab ✅ · ncloud ✅ · S-03은 **로그인 뒤에만** ✅ |
| 대가 | 시연 환경이 외부에 열리면 다시 판단해야 한다 |

---

## 제안 — C

**A와 실질적으로 같고, 우리가 통제할 수 없는 한 지점만 막는다.**

라이선스는 `distribute`를 허용하지만, 공개 URL로 뿌리면 **받는 사람이 연구
목적으로 쓰는지 우리가 알 수 없다.** 그 한 가지가 팀이 스스로 좁힌 이유일
것이고, 그 부분은 유지할 값이 있다.

**구체적으로 이렇게 쓰자는 것이다.**

> **BR-01 [데이터]** Intel 데이터셋은 Intel Research Use License를 따른다.
> **연구 목적에 한해** 사용·복제·표시할 수 있으며, 접근이 통제된 연산
> 환경(대여 GPU, 팀 전용 저장소, 로그인이 필요한 사내 화면)에 복제하는 것을
> 허용한다. **공개 저장소·공개 URL에 올리지 않고 상업적으로 쓰지 않는다.** ◆

그리고 **A-8과 NFR-07의 문구도 함께 고쳐야 한다.** 지금은 "외부 업로드 금지",
"외부 전송 0건"이라 새 BR-01과 어긋난다. BR-14가 "결정이 바뀌면 관련 문서를
모두 동기화한다"이다.

---

## 확인이 더 필요한 것 하나

**"research purposes"에 이 프로젝트가 들어가는가.**

학교 캡스톤이고 발표·평가가 목적이므로 들어간다고 본다. 다만 **광일기공에
실제 납품하거나 제품화하면 그때는 `solely for research purposes`를 벗어난다.**

- 지금 결정: 연구 목적으로 진행 → 라이선스 안
- 나중에 제품화 논의가 나오면 **Intel에 별도 라이선스를 문의해야 한다**
  (README에 연락처가 있다 — `jose.a.lopez@intel.com`)
- 라이선스에 *"A separately licensed, higher-fidelity version is available
  for purchase"* 라고 적혀 있어 상용 경로가 따로 있다

---

## 결정하면 고칠 파일

| 파일 | 무엇 |
|---|---|
| `REQUIREMENTS_v2.md` | BR-01 문구 |
| `PROJECT_CONTEXT.md` | BR-01 · "두 원본 문서가 서로 다른 지점" 절 삭제 |
| `CONVENTION.md` | BR-01 행의 `[확인 필요]` 제거 |
| `AGENTS.md` · `CLAUDE.md` | 같은 문구 |
| `REQUIREMENTS_v2.md` A-8 · NFR-07 | "외부 업로드 금지" → 새 문구에 맞춤 |
| `ARCHITECTURE.md` | 미정 사항 표의 BR-01 행을 확정으로 |

**한 번 정하면 여섯 군데가 한꺼번에 닫힌다.**

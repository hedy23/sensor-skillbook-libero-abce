# 파일 안내와 한 시행 재생하기

[실험 방법](METHODS.md) · [분석 계획](ANALYSIS.md) · [원본 묶음](https://github.com/hedy23/sensor-skillbook-libero-abce/releases)

## 파일 이름 읽기

예를 들어 `T3-P01-E`는 뒤쪽 그릇 옮기기, 기준 측정 첫 번째 시작 조건, E 방식이다. `T3-01-E`는 같은 과제의 본실험 첫 번째 조건이다. P가 붙은 조건은 본실험과 공유하지 않는다. 같은 단계·과제·시작 번호의 끝 글자를 A, B, C, E로 바꾸면 네 방식의 짝을 찾을 수 있다.

단계 이름은 기준 측정 `calibration`, 본실험 `main`이다. 기준 측정에는 과제당 12회, 본실험에는 과제당 40회가 있다. 모델이 보지 못한 상태, 저장 전용 촉각과 촬영 카메라 자료는 사후 분석에만 사용한다.

## 요약과 분석 파일

단계가 완료되면 `docs/tables/<단계>/`에 공개한다. 표는 UTF-8 CSV다. 감각 전송량은 원시 배열 바이트 수다. 센서 파일과 비디오를 합친 디스크 사용량과 다르다.

| 파일 | 단위와 용도 |
| --- | --- |
| `episodes.csv` | 1행이 한 시행이다. 초기 조건, 순번, 종료 이유, 제어 명령·관측·모델 호출 수, 토큰 및 원본 해시가 있다. |
| `calls.csv` | 1행이 한 모델 응답이다. 관측 시점과 명령, 실제 실행 행 수, 모델이 방금 본 채널, 요청한 채널과 응답 시간을 구분한다. |
| `native_actions.csv` | 1행이 시뮬레이터에 전송한 한 명령이다. Panda는 7차원, M3L은 3차원이며 뒤 네 열은 빈칸이다. |
| `arm_summary.csv`, `task_summary.csv` | 방식별 집계와 과제·방식별 집계다. |
| `cache.csv` | 전체, 첫 요청, 후속 요청, 캐시 적중량 0 및 양수인 요청의 지표다. |
| `budgets.csv` | 기준 측정에서 얻은 과제별 중앙값, 성공한 시행 수, 방식별 구성, 올림 후 한도와 시작 조건 제외 민감도다. |
| `outcomes.csv` | 종료 유형, 동작 수, 모델 측 관측과 시뮬레이터 측 관측 건수를 함께 묶었다. |
| `response48.csv`, `response48_by_arm.csv` | 본실험에서 48번째 모델 응답까지와 그 이후의 관측·이동·종료를 나눈 표와 전체·수프 캔별 집계다. |
| `scene_counts.csv` | 각 한도에서 같은 시작 조건의 네 방식 중 몇 개가 성공했는지 센다. `mixed`는 한 방식 이상 성공하고 한 방식 이상 실패한 조건 수다. 본실험 도중 추가한 기술 통계다. |
| `reconnections.csv`, `uninterrupted_scenes.csv` | 본실험 중 대화가 복구된 시점과 복구가 있었던 시작 조건을 네 방식 모두에서 뺀 보조 집계다. |
| `sensor_use.csv` | 방식·센서별로 반환한 횟수와 새로 입력한 횟수, 해당 시행 수를 구분한다. |
| `lab.csv` | 실험대에서 가열 종료 회차, 확인 누름, 힘과 장착 조건 등을 구분해 저장한다. |
| `lab_force.csv` | 500Hz 원본으로 다시 계산한 200ms 평균 힘의 최댓값과 12 N 최초 초과 시점, 그리퍼 제어값이다. |
| `media.csv`, `archives.csv` | 공개한 영상의 프레임 수·재생 시간·해시와 배포 ZIP의 파일명·크기·해시·포함 시행 목록이다. |
| `paired.csv`, `paired_scenes.csv` | 본실험의 네 한도에서 방식 간 짝비교와 주 비교 조건의 장면별 성패다. |
| `sensitivity.csv` | 본실험 주 비교에서 과제 집합을 바꾼 뒤 남은 표본의 결과다. |
| `audit.json` | 전체 개수와 집계, 시각, 짝지어진 조건 수를 기록한다. |
| `archives.csv` | 공개한 분할 ZIP의 파일명, SHA-256, 바이트 수와 포함된 시행 목록이다. |

`n`은 시행표에서 실제 제어 행 수, 집계표에서 표본 수를 뜻한다. `rows`는 초기화·정지 관측·완료까지 포함한 키트 요청 수다. `turns`는 모델 응답 수, `moves`는 한 목표를 향하는 유효한 이동 요청 수, `observe`는 정지 중의 단독 센서 요청 수다. 첫 관측은 로봇이 움직이기 전의 0행이다.

`success`는 해당 단계의 최대 한도 안에서 완료 선언과 키트 판정을 모두 통과했는지 나타낸다. 본실험의 `success_0.8`, `success_1.0`, `success_1.25`, `success_1.5`는 동일 시행에 대한 누적 지표다. `limit_*` 열은 과제별 공통 상한이다. 기준 측정에는 `max_rows` 한 개만 사용한다. 내부 호환용 JSON의 기준 측정 `caps` 및 `wins` 배열에는 같은 값이 반복돼 있으므로 한 번만 센다.

`input_tokens`는 캐시를 포함한 전체 입력이다. `uncached_input_tokens`는 일반 입력, `cached_input_tokens`는 재사용한 입력이다. `output_tokens`에 추론 토큰 수가 포함된다. `model_s`는 모델 호출별 시간을 합친 값이다. `elapsed_s`는 해당 시행이 처음 예약된 때부터 저장될 때까지의 경과 시간으로 환경 생성, 메모리 대기, 호스트 교체 대기와 영상 저장을 포함할 수 있다. `context_restarts`는 첫 응답 이후 새 모델 대화 블록이 시작된 횟수다. `stop=finish`도 물리 판정이 실패하면 성공이 아니다.

## 원본 압축파일

각 ZIP은 따로 풀 수 있다. 같은 과제가 여러 묶음에 걸쳐 있다면 필요한 시작 번호가 있는 ZIP을 `archives.csv`의 `ids`에서 찾는다. 전체 재현에는 같은 단계의 모든 ZIP이 필요하다. 중첩 ZIP을 직접 열거나 Python으로 읽는다. 파일은 단일 시행별로 다음 구조를 갖는다.

```text
work/
  runs/<ID>/
    started.json
    summary.json
    raw.zip
    replay.mp4
    turns/0000.json
    inputs/0000_look_left.png
  manifests/<묶음>.zip.json
```

- `started.json`과 `summary.json`에는 배정 조건, 시각, 집계 및 확인용 해시가 있다. 판정 실험군과 과제 이름 외에 로컬 계정이나 서비스 인증 정보는 내보내지 않는다.
- `turns/`는 모델이 받은 관측과 요청별 계량 기록, 실제 행동 JSON이다. 파일 번호는 0부터, 공개 CSV의 응답 번호는 1부터 시작한다. `inputs/`는 해당 관측에 첨부한 PNG 원본이다. 첫 요청에는 공통 지시문이 들어가며 다음 요청부터 새 관측을 보낸다. 대화에 포함되지 않은 내부 추론은 공개 데이터에 없다.
- `raw.zip/requests.jsonl`은 모든 네이티브 요청과 키트 응답을 담는다. `request.actions` 배열은 한 행씩이다. `response.file`이 가리키는 `observation_*.npz`는 실제로 그때 전달된 센서 배열이다. 감각이 없는 응답에는 이 파일이 없다.
- `raw.zip/physics.npz`에는 초기 상태부터 각 행까지 관절 상태, 속도와 구동기 제어값이 있다. `widths` 순서로 `qpos_qvel_ctrl`을 분할한다. 물리 엔진의 모든 내부 변수를 담은 단독 체크포인트는 아니다. 재생은 키트와 저장한 시작 조건·명령을 사용한다.
- `raw.zip/contact-raw.npz`에는 양쪽 패드의 500Hz 힘 배열과 시점이 있다. Panda의 `contact-solver.npz`에는 접촉 제약 정보가, `terminal.json`에는 최종 판정이 추가된다. M3L의 판정은 마지막 응답에 있다.
- `replay.mp4`는 시작 상태와 종료 상태를 포함한 기록용 외부 영상이다. Panda는 4행, M3L은 8행 간격이다. 끝 화면을 약 1초 더 유지했다. 모델에 주지 않은 화면이 포함되며, 촉각·소리의 시간 분석에는 원본 배열의 시각을 사용한다.

기준 측정과 본실험의 ZIP을 섞지 않도록 해시를 확인한 다음 저장소 루트의 `work` 아래로 푼다. 다음 예시는 첫 번째 T3 기준 측정 묶음에 해당한다. `releases` 아래에 필요한 파일을 내려받은 경우다.

```bash
mkdir -p work
(cd releases && grep 'calibration-T3-01.zip$' calibration-SHA256SUMS.txt | sha256sum -c -)
unzip -q releases/calibration-T3-01.zip -d work
bash report/replay.sh T3-P01-E
```

재생에는 [키트 설치](METHODS.md)가 필요하다. 모델을 호출하지 않는다. 새 환경에서 처음부터 저장한 명령을 실행하고 모든 제어 경계의 물리 상태, 요청별 채널 배열, 최종 성공 여부를 대조한다. 환경, 렌더러와 버전이 다르면 픽셀 단위 비교가 실패할 수 있다.

[별도로 재생한 표본](data/replay-checks.json)에는 각 관측 방식의 예와 원래 실패한 시행도 포함한다. `native_commands`는 실행한 제어 명령 수, `physics_snapshots`는 초기 상태와 모든 제어 경계의 수, `channel_arrays`는 실제 반환된 개별 센서 배열의 수다. `exact`는 저장한 값과 재생한 값의 일치 여부이고, `success`는 해당 과제의 성공 여부다. 이 재생은 실험 횟수에서 제외했다.

## 종료와 관측에 관한 추가 분석

기준 측정 초기에 실험대 과제에서 추정은 맞아도 힘 조건을 통과하지 못하는 예가 있어 기술 통계를 추가했다. 주 지표 및 기존 판정은 그대로 유지했다.

- `outcomes.csv`의 `within_limit`은 기준 측정 자체의 성공 또는 본실험 1.25배 이내 성공이다. `later_success`는 1.25배를 넘긴 뒤 1.5배 안에서 성공한 경우다. `finish_failed_at_cap`과 `finish_failed_before_cap`은 실제 실행 상한까지 간 경우와 그보다 일찍 완료를 선언해 실패한 경우다. 남은 한도가 성공을 보장하지는 않는다. 포기와 연속 명령 오류는 별개다.
- 한 시점에 센서 4종을 반환하면 `sensor_packets`를 4건으로 센다. `shown_packets`는 한 모델 입력에 새로 제시한 채널을 합한 수다. 예전 대화에 포함된 과거 관측은 거듭 세지 않는다. `shown_kinds`는 한 시행에서 새로 제시한 적이 있는 채널 종류 수다. `sensor_use.csv`의 `shown`에는 모델을 위한 이미지와 수치 요약이 모두 들어간다. 실제 추론에 얼마나 영향을 줬는지는 알 수 없다.
- `lab.csv`의 `expected`는 마지막 가열 회차, `estimate`는 모델의 보고값이다. `exact`는 둘이 같은지 나타낸다. `endpoint_ok`는 보고가 맞고 확인 누름까지 한 번 더 했을 때 1이다. `peak_200ms_N`은 키트에서 두 패드 중 큰 수직 하중의 200ms 이동평균이 기록한 최댓값이다. 키트는 반올림 전에 12 N 이하인지 판정해 `sustained_ok`에 쓴다. 성공에는 올바른 시료의 장착·잠금과 버튼 해제, 무효 누름이 없다는 조건 등도 필요하다. 여러 조건이 동시에 실패할 수 있다.

센서 수신 방식과 관계없이 전체 촉각 기록에서 초기 시점을 제외하고 5개 틱마다 각 패드의 77점 수직 하중을 합산했다. 두 합 중 큰 값으로 100Hz 시계열을 만든 다음 직전 20개 표본의 합을 20으로 나눈다. 첫 20개 이전은 비어 있는 자리를 0으로 둔다. `first_above_12_row`는 최초 초과를 포함한 제어 행이다. `before_ready`는 키트의 첫 준비 시각과 최초 초과 시각이 모두 있을 때만 계산한다. `gripper_segments`의 각 쌍은 그리퍼 명령값과 연속 유지 행 수다.

키트의 `lab_321_0` 참조 기록에서 마지막 제어 축은 −1, +1, 0을 모두 사용한다. 전체 514행 중 명령값 0은 105행이다. 여기서 사용한 공통 제어기는 `keep`이 주어지면 직전 열기 또는 닫기 명령을 다시 보낸다. 실험대에서 힘 초과가 나타나는 원인으로 이 차이를 검토할 수 있다. 다른 제어기로 같은 시행을 반복하지 않았으므로 원인을 단정할 수 없다.

### 대화가 복구된 시행

응답 도중의 통신 문제와 입력 길이 한도에 대비해 저장한 명령을 같은 초기 상태에서 재생하고, 관측과 입력 이미지의 해시를 확인한다. 새 대화에는 현재 관측, 직전 최대 10회분의 수치 관측과 결정이 들어간다. 이전 이미지 자체는 다시 입력하지 않는다. `reconnections.csv`에서 `turn`은 복구 후 첫 응답 번호, `sim_before`는 복구 전 실행한 명령 수다. `past_primary`는 이때 이미 1.25배를 넘겼으면 1이다.

주 비교에는 복구된 회차도 포함한다. 복구 영향을 살피는 추가 분석에서는 한 방식이라도 중간 복구가 있었던 시작 조건을 네 방식 모두에서 제외한다. 이렇게 남긴 조건은 처음 배정한 전체 표본과 구성이 다를 수 있다. 첫 응답 이전에 실행 경로만 다시 연결한 경우는 중간 복구로 세지 않는다.

### 과거의 48회 제한과 비교하기

[이전 SO-101 고난도 실험](https://github.com/hedy23/so101-keypose-sensing-hard/blob/main/METHODS.md)에서 캔 과제는 관측·이동·종료 등을 합해 최대 48번 응답하도록 제한했다. 이번 실험에서는 같은 한도를 적용하지 않는다. 첫 번째 본실험 반복에서 수프 캔을 옮기는 C의 응답이 48회를 넘어, 10회 전체를 대상으로 보조 집계를 추가했다. 두 연구는 시뮬레이터와 과제, 정책이 달라 성공률을 직접 비교할 수 없다.

`first_`에는 첫 48회까지, `later_`에는 49회부터 마지막 응답까지의 횟수를 적었다. `move`는 목표 자세 명령을 낸 응답 수이고 `steps`는 실제 실행한 제어 명령 수다. `within_limit_after_48`은 48회를 넘겼으면서 1.25배 안에 성공한 시행 수다. `final_success_after_48`은 1.5배까지 본 경우다. 두 열은 실제 궤적이 언제 끝났는지 보여준다. 정책이 미리 48회 제한을 알았다면 같은 식으로 행동했을지는 이 자료만으로 알 수 없다.

## 결과 페이지 다시 만들기

결과 파일이 공개된 뒤에는 Python 3.11 이상에서 `python -B report/check_public.py`를 실행한다. 별도 패키지나 모델 계정 없이 CSV에서 입력 이미지 수와 응답 수, 동작 수, 시작 조건별 성패, 한도, 성공률과 캐시 비율을 다시 계산해 페이지 자료와 대조한다. 동영상의 SHA-256도 확인한다. ZIP을 모두 내려받았다면 `--archives releases`로 묶음별 해시를 확인할 수 있다. `python -B report/figures.py`는 이 검사를 통과하면 결과 표를 사용해 README 도표를 다시 그린다. 원본 시뮬레이션까지 점검할 때는 아래 절차를 사용한다.

Python 3.12, NumPy, Tk를 사용할 수 있는 호스트에서 저장소 루트로 이동한다. 원본 전체를 풀었다면 아래 순서대로 실행한다. 로컬에서 일부 기록만 읽어 볼 때는 `verify.py`에서 `--strict`를 빼고 `export.py --partial`을 사용한다. 각 단계의 복원 자료는 기존 그래프와 CSV에 덮어쓰므로 별도의 작업 사본이 편리하다.

```bash
python -B -m unittest discover -s tests
python -B report/verify.py --strict
python -B report/verify.py --main --strict
python -B report/export.py
python -B report/gallery.py "$S_HOME/Bench-Kit"
python -B report/diagnostics.py
python -B report/force_audit.py --kit "$S_HOME/Bench-Kit"
python -B report/preview.py
```

기준 측정만 별도로 복원할 때는 본실험 검사를 생략하고 `python -B report/export.py --calibration-only`를 사용한다. `gallery.py`는 방금 내보낸 단계만 읽는다. 영상 전체를 디코딩할 때는 ffprobe가 설치된 환경에서 `python -B report/media_audit.py calibration`과 `python -B report/media_audit.py main`을 각각 실행한다. 검산 목록은 단계별 `media.csv`에 저장된다. `python -B report/release_data.py calibration`과 `python -B report/release_data.py main`은 시행 단위로 원본을 보존해 과제별 ZIP과 `archives.csv`를 만든다.

웹 페이지는 [로컬 미리보기](http://127.0.0.1:8816/)에서 확인한다. 보고서의 실제 관측 예시는 각 과제 첫 번째 A 시행에서 뽑는다. 초기 시점 이후 전체 7종을 받은 모델 응답 직전 중 한쪽 패드 합력의 최댓값이 가장 큰 구간을 사용한다. 동률은 앞선 시점을 쓴다. 각 시행의 성공 또는 실패는 예시 선택에 사용하지 않는다.

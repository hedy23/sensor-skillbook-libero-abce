# Sensor Skillbook · 18개 조작 과제와 네 가지 관측 방식

*Paired evaluation of sensor delivery strategies under shared motion budgets*

[**영상 216개와 실제 센서 보기**](https://hedy23.github.io/sensor-skillbook-libero-abce/?phase=calibration) · [원본 ZIP](https://github.com/hedy23/sensor-skillbook-libero-abce/releases/tag/v0.1-calibration) · [실험 방법](METHODS.md) · [분석 계획](ANALYSIS.md) · [자료 해설](DATA.md)

**기준 측정 216회 완료 · 본실험 720회 진행 중**

로봇이 모든 센서를 자동으로 받을 때와 필요한 센서를 직접 고를 때, 같은 수의 제어 명령으로 얼마나 자주 과제를 끝낼까? [이전 SO-101 연구](https://github.com/hedy23/so101-keypose-sensing-hard)에서 관측에 쓰는 모델 호출도 제한에 포함했다. 이번에는 로봇의 제어 명령 수를 제한하고 관측 요청과 모델 호출은 따로 센다.

이 실험은 조원 [jhyeong687](https://github.com/jhyeong687)이 만든 [Sensor Skillbook Benchmarks](https://jhyeong687.github.io/sensor-skillbook-benchmarks/)를 참고하고 [Bench-Kit v5.3.0](https://github.com/jhyeong687/sensor-skillbook-benchmarks/releases/tag/v5.3.0)의 시뮬레이터, 센서 인터페이스와 종료 판정을 사용했다. 이번 연구에서 추가한 부분은 모델 제어기, 짝지은 시작 조건, 기준 측정, 동작 한도 및 통계 분석이다.

| 구분 | 시작 조건 | 실행 수 | 용도 |
| --- | ---: | ---: | --- |
| 기준 측정 | 과제당 3개 × 18 | 216 | 공통 동작 수 결정 |
| 본실험 | 과제당 10개 × 18 | 720 | 네 방식의 성공률과 관측 비용 비교 |

네 방식에 같은 초기 상태를 배정한다. A는 7종을 자동으로 받고, B는 고정 4종만 자동으로 받는다. C는 한 번에 한 종류씩 요청한다. E는 C처럼 요청하거나 목표 자세를 지정하면서 끝에 받을 센서를 고른다. 한 에피소드에서 제어 명령이 몇 행 쓰였는지 기록하고 같은 궤적에서 0.8배, 1.0배, 1.25배, 1.5배 이내에 성공했는지 평가한다. 주 비교 한도는 1.25배다.

## 1배는 어떻게 정했나

과제마다 12회 중 성공한 시행의 동작 수를 모아 중앙값을 구했다. 그 값을 네 방식에 공통으로 쓴다. 기준 측정에서 216회 중 150회(69.4%)가 성공했다. 네 방식의 초기 상태는 54개 조건에서 모두 일치했다. 본실험 성적은 측정이 끝나고 검산한 뒤 공개한다.

![과제별 1배 기준과 네 동작 한도](docs/limits.svg)

- **G1 · G2** 과제는 각각 12건 중 두 건이 성공했다. 적은 표본에 의존하는 기준이다. [기준 측정 표](docs/tables/calibration/budgets.csv)에 시작 조건을 하나씩 빼면 기준이 어떻게 변하는지도 기록했다.
- **lab**은 12회 모두 키트의 200ms 평균 힘 12 N 제한을 넘었다. 11회는 가열 종료와 확인 누름 조건을 충족했다. 공식 성공은 0회이므로 사전 규칙에 따라 조원 키트의 외부 참조 514동작을 1배로 쓴다. [힘 초과 시점](docs/tables/calibration/lab_force.csv)과 [공통 그리퍼 제어 방식의 한계](DATA.md)를 함께 확인할 수 있다.
- [확정한 동작 한도와 본실험 배정표](data/main.json)를 기준으로 720회를 진행한다. [확정 기록](data/freeze.json)에서 기준 측정의 마지막 시각, 한도를 고정한 시각, 본실험 첫 모델 요청의 순서를 확인할 수 있다. 주 비교에서 lab을 뺀 결과도 별도로 제시한다.

## 기준 측정 원본

한국 시각 2027-01-02 01:25 ~ 2027-01-02 05:28에 기록했다. [모델 응답 5,186건](docs/tables/calibration/calls.csv)과 [제어 명령 39,841행](docs/tables/calibration/native_actions.csv)을 대조했다. 전체 입력 토큰 중 90.4%가 캐시에서 처리됐다. 이 비율만으로 캐시가 성공률이나 응답 시간에 끼친 영향을 추정할 수 없다.

[같은 장면에서 4개 방식 재생](https://hedy23.github.io/sensor-skillbook-libero-abce/?phase=calibration&task=T3&rep=1&arm=E#compare) · [센서 7종의 실제 예시](https://hedy23.github.io/sensor-skillbook-libero-abce/sensors.html?phase=calibration&task=Heat) · [시행별 표](docs/tables/calibration/episodes.csv) · [압축 파일 색인](docs/tables/calibration/archives.csv) · [별도 재생 점검](data/replay-checks.json)

이 저장소는 LIBERO에서 고른 15개 과제에 온도 대조, 가상 실험대, 핀 삽입을 더한 별도 연구다. LIBERO 전체의 표준 점수나 실제 로봇의 성능으로 해석할 수 없다. 기준 측정의 결과는 본실험 성공률에 합치지 않는다.

[실험 규칙](report/stages.py) · [모델 공통 지시문](report/policy.txt) · [제어기](report/runner.py) · [기록 검산](report/verify.py)

# Sensor Skillbook · 18개 조작 과제와 네 가지 관측 방식

*Paired evaluation of sensor delivery strategies under shared motion budgets*

**기준 측정 진행 중**　[실험 설계와 재현 절차](METHODS.md) · [기준 측정 배정표](data/calibration.json) · [본실험 배정표와 외부 참조](data/protocol.json) · [참조 시연 길이 155편](data/reference_lengths.csv)

로봇이 모든 센서를 자동으로 받을 때와 필요한 센서를 직접 고를 때, 같은 수의 제어 명령으로 얼마나 자주 과제를 끝낼까? [이전 SO-101 연구](https://github.com/hedy23/so101-keypose-sensing-hard)에서 관측에 쓰는 모델 호출도 제한에 포함했다. 이번에는 로봇의 제어 명령 수를 제한하고 관측 요청과 모델 호출은 따로 센다.

이 실험은 조원 [jhyeong687](https://github.com/jhyeong687)이 만든 [Sensor Skillbook Benchmarks](https://jhyeong687.github.io/sensor-skillbook-benchmarks/)를 참고하고 [Bench-Kit v5.3.0](https://github.com/jhyeong687/sensor-skillbook-benchmarks/releases/tag/v5.3.0)의 시뮬레이터, 센서 인터페이스와 종료 판정을 사용했다. 이번 연구에서 추가한 부분은 모델 제어기, 짝지은 시작 조건, 기준 측정, 동작 한도 및 통계 분석이다.

| 구분 | 시작 조건 | 실행 수 | 용도 |
| --- | ---: | ---: | --- |
| 기준 측정 | 과제당 3개 × 18 | 216 | 공통 동작 수 결정 |
| 본실험 | 과제당 10개 × 18 | 720 | 네 방식의 성공률과 관측 비용 비교 |

네 방식에 같은 초기 상태를 배정한다. A는 7종을 자동으로 받고, B는 고정 4종만 자동으로 받는다. C는 한 번에 한 종류씩 요청한다. E는 C처럼 요청하거나 목표 자세를 지정하면서 끝에 받을 센서를 고른다. 한 에피소드에서 제어 명령이 몇 행 쓰였는지 기록하고 같은 궤적에서 0.8배, 1.0배, 1.25배, 1.5배 이내에 성공했는지 평가한다. 주 비교 한도는 1.25배다.

이 저장소는 LIBERO에서 고른 15개 과제에 온도 대조, 가상 실험대, 핀 삽입을 더한 별도 연구다. LIBERO 전체의 표준 점수나 실제 로봇의 성능으로 해석할 수 없다. 기준 측정의 결과는 본실험 성공률에 합치지 않는다.

[실험 규칙](report/stages.py) · [모델 공통 지시문](report/policy.txt) · [제어기](report/runner.py) · [기록 검산](report/verify.py)

# F1-6 F1 기능 검수

F1(면접 준비) 완료 조건을 가상 데이터로 확인한다. 실행 방법은 [run.py](run.py) 위쪽 설명. 결과 `results/report.json`은 실제 원티드 공고 문구를 담아서 커밋하지 않는다 (이용 약관 [미정]).

## 입력 (26.10.29)
| 이력서 (`data/samples/`) | 직무 | 공고 |
|---|---|---|
| `resume_01_junior_backend` | AI 엔지니어 | 원티드 394235 |
| `resume_02_si_developer` | AI 엔지니어 | 원티드 380872 |
| `resume_03_data_scientist` | 데이터 사이언티스트 | 가상 공고 텍스트 붙여넣기 |

- 이력서 1·2는 백엔드·SI 경력으로 AI 엔지니어 직무에 지원하는 직무 전환 상황이다 (공고가 요구하는 모델링 경험이 이력서에 없다).
- 이력서 텍스트 PDF는 `model-labs/resume-parsing/run.py`가 만든다. 이 검수에서 다시 실행한 F1-2 결과를 썼고, 기존 `resume-parsing/results/`는 바꾸지 않았다.
- OpenAI(`gpt-4o-mini` 기본값, `.env`의 `LLM_MODEL`이 있으면 그 값)와 원티드 API를 실제로 호출했다.

## 기계 확인 결과
| 조건 | 결과 |
|---|---|
| 이력서·공고 구조화 JSON 스키마 검사 | 6/6 통과 (이력서 3 + 공고 3) |
| 질문이 역량마다 1개 | 3세트 모두 통과 (5개, 역량 ID 일치) |
| 채용절차법 금지 항목 질문 | 0건 (`banned_terms`) |
| 질문마다 이력서 또는 공고 근거 기록 | 3세트 모두 5/5 (근거 문자열이 있는 경우만 센다) |
| 스캔 PDF | 422 `NO_TEXT_EXTRACTED`와 안내 문구 |
| 없는 원티드 공고 | 502 `JOB_POSTING_FAILED`와 붙여넣기 안내 |

## 사람이 확인할 것 (미완료)
- [x] "각 질문에 이력서나 공고 키워드가 하나 이상 들어간다"를 3세트 모두 사람이 확인했다 (이소정, 26.10.29). 질문과 근거 표는 `results/report.json`의 `questions`에 있다. 기계 확인은 근거 문자열이 있는지만 본다.

## 발견한 것
- **근거가 문자열 `"null"`로 나온다**: 5문항 3세트 15문항 중 `resume_basis`·`posting_basis`에 JSON null 대신 문자열 `"null"`이 6번 나왔다. `question_generation.py`는 값이 있는지만 봐서 `"null"`도 근거로 센다. 100행의 `MAX_SAME_BASIS` 집계와 217행의 `with_resume_basis`·`with_posting_basis` 로그 수치가 이 값 때문에 틀릴 수 있다. 이 PR에서는 고치지 않았고, F1-4 수정이 필요하다.
- 같은 입력을 두 번 돌렸을 때 질문이 달라진다 (LLM 비결정). 첫 실행에서는 이력서 1의 `deployment_operation` 질문에 근거가 둘 다 없었지만 두 번째 실행에서는 모두 있었다. 근거 없는 질문이 나올 수 있다는 뜻이다.

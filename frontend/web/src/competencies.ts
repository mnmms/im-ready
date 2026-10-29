// Competency names by id, copied from backend/app/rubric/*.toml (the source).
// shortcut: POST /sessions returns only competency_id; read the names from the API once it sends them
const NAMES: Record<string, string> = {
  problem_solving: '문제 정의·원인 분석',
  model_development: '모델 설계·학습·실험',
  data_handling: '데이터 구축·전처리',
  deployment_operation: '서비스 적용·운영·평가',
  collaboration: '협업·의사소통',
  problem_definition: '문제 정의·가설 수립',
  data_analysis: '데이터 분석·통계적 추론',
  modeling_validation: '모델링·검증',
  communication: '분석 결과 전달',
  business_impact: '비즈니스 성과 연결',
}

export const competencyName = (id: string) => NAMES[id] ?? id

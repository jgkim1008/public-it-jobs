from collector.rules import guess_career, is_exam_notice, is_it


def test_is_it_positive(R):
    assert is_it("2026년 한국전력공사 전산직 신입 채용", R)
    assert is_it("정보보호 전문임기제 공무원 채용", R)
    assert is_it("한국자활복지개발원 전산 담당 채용", R)  # 기관명의 '개발'은 지워지고 '전산'으로 판정


def test_is_it_exclusions(R):
    assert not is_it("2026년 제4차 한국자활복지개발원 직원채용 공고", R)
    assert not is_it("인천도시개발공사 시설직 채용", R)
    assert not is_it("공항 보안검색요원 채용", R)
    assert not is_it("서울교육대학교 대학회계시설관리직(경비원) 채용 모집 공고", R)


def test_is_exam_notice(R):
    assert is_exam_notice("2027년도 국가공무원 공개경쟁채용시험 등 일정 공고", R)
    assert is_exam_notice("2027년도 우정9급(계리) 공무원 공개경쟁채용시험 일정 등 사전 공고", R)
    assert is_exam_notice("2026년도 제4회 전남광주통합특별시 지방공무원 경력경쟁임용시험(농업, 수산) 계획 공고", R)
    assert not is_exam_notice("2026년 제2회 대전광역시 지방공무원 공개(경력)경쟁 임용 필기시험 합격자 발표 및 인성검사·면접시험 시행계획 공고", R)
    assert not is_exam_notice("2026년도 국가공무원 7급 공개경쟁채용 면접시험 세부일정 및 응시자 준수사항 공고", R)
    assert not is_exam_notice("2026년 하반기 울산광역시 전입시험 안내", R)


def test_guess_career():
    assert guess_career("전문임기제공무원 경력경쟁채용시험 공고") == "경력"
    assert guess_career("신입 및 경력 채용") == "신입/경력"
    assert guess_career("직원 채용 공고") is None

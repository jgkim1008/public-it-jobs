from collector.rules import guess_career, is_exam_notice, is_it


def test_is_it_positive(R):
    assert is_it("2026년 한국전력공사 전산직 신입 채용", R)
    assert is_it("정보보호 전문임기제 공무원 채용", R)
    assert is_it("한국자활복지개발원 전산 담당 채용", R)  # 기관명의 '개발'은 지워지고 '전산'으로 판정


def test_is_it_exclusions(R):
    assert not is_it("2026년 제4차 한국자활복지개발원 직원채용 공고", R)
    assert not is_it("인천도시개발공사 시설직 채용", R)
    assert not is_it("공항 보안검색요원 채용", R)
    assert not is_it("2027년 성베드로학교 학교보안관 채용계획 공고", R)
    assert not is_it("인천항보안공사 출입증발급 전담원 채용", R)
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


def test_is_it_ascii_keywords_need_word_boundary(R):
    assert not is_it("경북대학교 대경ORBIT공유대학사업단 전담인력 채용공고", R)
    assert not is_it("2026년도 NAIS-제5차 정규직(행정일반) 채용 공고", R)
    assert is_it("IT 인프라 운영 담당 채용", R)
    assert is_it("디지털AI교육 전담인력 채용", R)  # 한글과 붙은 AI는 인정


def test_is_job_followup(R):
    from collector.rules import is_job_followup

    assert is_job_followup("중소벤처기업부 일반임기제공무원(전산사무관) 채용시험 서류전형 합격자 및 면접전형 계획 공고", R)
    assert is_job_followup("지식재산처 전문임기제 나급(인공지능 기획) 경력경쟁채용시험 최종합격자 공고", R)
    assert not is_job_followup("국립부경대학교 한시임기제 공무원(6호, 전산) 경력경쟁채용 공고", R)


def test_is_it_exclusion_does_not_erase_real_it_terms(R):
    # 제외 구문(보안관, 보안요원, 보안공사)이 진짜 IT 단어를 지우면 안 된다
    assert is_it("사이버 보안관제 요원 채용", R)
    assert is_it("정보보안관제센터 기간제근로자 채용", R)
    assert is_it("정보보안요원 채용", R)
    assert is_it("정보보안공사 감리 채용", R)


def test_alio_keywords_used_for_detail_text(R):
    assert R.alio_keywords and "방송통신" not in R.alio_keywords and "정보통신" not in R.alio_keywords
    assert is_it("한국자활복지개발원 / (무기계약직) 정보기술", R, R.alio_keywords)
    assert not is_it("한전KDN 전력통신 업무보조원 / 현장보조원 / 계약직", R, R.alio_keywords)
    assert not is_it("한국방송통신전파진흥원 시니어인턴", R, R.alio_keywords)
    assert is_it("근무분야 일반직,전산직,계약직", R, R.alio_keywords)

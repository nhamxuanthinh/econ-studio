# DANH SÁCH VIDEO — econ-studio
#
# Cách dùng:
# - Thêm đề tài mới vào CUỐI file (mục "Đề tài mới"): mỗi đề tài một dòng đánh số,
#   ghi chú (số liệu, góc nhìn muốn nói) ở dòng thụt vào bên dưới, bắt đầu bằng "ghi chú:".
# - Ngôn ngữ: dòng "lang: ko" (Hàn) hoặc "lang: ja" (Nhật) áp cho các đề tài bên dưới nó,
#   hoặc ghi "[ja] đề tài" cho riêng một dòng.
# - Đưa vào hàng đợi: .venv\Scripts\python -m studio add DANH_SACH_VIDEO.md
#   (đề tài đã có trong hàng đợi tự bỏ qua, chỉ đề tài mới được thêm, số video đánh tiếp 09, 10…)
# - Xem tiến độ: .venv\Scripts\python -m studio queue
# - KHÔNG sửa chữ của đề tài đã đưa vào hàng đợi (sửa chữ = thành đề tài mới). Muốn bỏ một đề tài
#   chưa làm: thêm [x] vào đầu dòng.
# - Các dòng bắt đầu bằng # (như dòng này) chỉ để đọc, máy bỏ qua.

lang: ko

## Đã làm xong — 8 nghịch lý giá món đồ trong bếp (Hàn Quốc)
## 01-ko … 04-ko: video ở data/upload/<số>-ko/

1. 우유값: 덜 마시는데 왜 더 비싼가
   ghi chú: tiêu thụ sữa tươi giảm nhưng giá tăng; 원유가격 연동제 / 용도별 차등가격제; 2026 FTA 미국·EU 유제품 관세 0%; 멸균우유 수입 급증
2. 김값: 수출은 역대 최대인데 왜 밥상 김은 비싸졌나
   ghi chú: 김 수출 1조 원 돌파 / 'K-김'; 국내 마른김 가격 급등; 수온 상승, 생산 면적
3. 쌀값: 남아도는데 왜 정부가 사들이나
   ghi chú: 1인당 쌀 소비 역대 최저; 시장격리, 양곡관리법 논쟁; 쌀값 반등
4. 참기름: 국산이라 믿었는데 깨는 어디서 오나
   ghi chú: 참깨 자급률; 수입 참깨 관세, 중국산 원산지 위반 단속

## Trong hàng đợi, chưa làm — 05-ko … 08-ko

5. 고등어: 국민 생선인데 왜 노르웨이산이 더 많나
   ghi chú: 국산 고등어 어획 감소, 크기 작아짐; 노르웨이산 수입 비중
6. 계란값: 한 판 값이 왜 내려오지 않나
   ghi chú: 조류인플루엔자, 산란계 사육 면적 기준 강화; 미국산 계란 수입
7. 꿀: 벌은 줄었다는데 왜 꿀은 안 팔리나
   ghi chú: 꿀벌 실종(군집 붕괴); 사양꿀 vs 천연꿀 등급; 국산 꿀 재고
8. 사과값: 금사과는 왜 내려오지 않나
   ghi chú: 재배 면적 감소, 기후변화로 재배지 북상; 수입 검역(사과 수입 금지) 논쟁

## Đề tài mới — thêm bên dưới dòng này


## Đợt 2 — 09-ko … 16-ko (Claude đề xuất 2026-12-13, chỉ làm tới kịch bản, chờ chủ kênh duyệt)

9. 한우: 소값은 떨어졌는데 왜 고깃집 한우는 그대로인가
   ghi chú: 한우 산지 소값(도매가) 하락, 사육 두수 과잉, 농가 적자; 식당·정육점 소비자가 유지; 유통 단계 마진; 한우 반값 행사
10. 라면: 밀가루값은 내렸는데 왜 라면값은 그대로인가
   ghi chú: 국제 밀·팜유 가격 하락; 라면 가격 인상·인하 이력(2023 정부 압박 인하); 원가 구성; 가격 하방경직성
11. 바나나: 지구 반대편에서 오는데 왜 국산 과일보다 싼가
   ghi chú: 1970~80년대 바나나는 귀한 과일; 1991 수입 자유화; 필리핀·에콰도르 대량 재배; 사과·배 등 국산 과일값과 비교
12. 인삼: 창고에 남아도는데 왜 홍삼은 비싼가
   ghi chú: 인삼 재배 면적·산지 가격 하락, 재고 누적; 홍삼 제품 가격·선물; 가공·브랜드 마진
13. 오징어: 국민 반찬이 왜 금징어가 됐나
   ghi chú: 동해 오징어 어획량 급감, 수온 변화, 중국 어선; 마른오징어·오징어채 가격; 수입 오징어 비중
14. 소주: 출고가는 내렸는데 왜 식당 소주는 6천 원인가
   ghi chú: 2024 기준판매비율 도입으로 출고가 인하; 식당 소주 가격 5천→6천 원; 마트 vs 식당 가격 차
15. 양파: 밭은 갈아엎는데 왜 마트 양파는 싸지 않나
   ghi chú: 산지 폐기, 산지 가격 폭락; 소매가와 산지가 차이; 저장·유통 비용; 수입 양파
16. 설탕: 국제 설탕값은 내렸는데 왜 설탕값은 안 내려오나
   ghi chú: 국제 원당 가격 하락; 국내 제당 3사 과점; 공정위 설탕 가격 담합 조사; 설탕 가격 인하 압박

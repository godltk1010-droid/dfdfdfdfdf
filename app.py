from flask import Flask, jsonify, render_template, request
import urllib.request
import json
import random

# ==========================================
# [TMAP API 설정] 발급받은 TMAP AppKey가 있다면 아래 입력하세요.
# 없거나 빈 문자열("")일 경우, 정밀 OSRM 도로망 매칭 엔진으로 자동 대체됩니다.
# ==========================================
TMAP_APP_KEY = ""


app = Flask(__name__)

@app.after_request
def add_cors_headers(response):
    response.headers.add('Access-Control-Allow-Origin', '*')
    response.headers.add('Access-Control-Allow-Headers', 'Content-Type,Authorization')
    response.headers.add('Access-Control-Allow-Methods', 'GET,PUT,POST,DELETE,OPTIONS')
    return response


# ==========================================
# [프론트엔드 연동 데스크톱 대시보드]
# templates/index.html의 주정차 단속 타이머 경고 기능 및 5초 주기 실시간 데이터 갱신 연동 완료.
# 백엔드 데이터 구조와 TMAP / OSRM 라우팅 엔진은 그대로 보존합니다.
# ==========================================

# 임시 주차장 데이터 (창원대학교 중심)
# - 난이도: "하" (초록색 마커 추천 - 넓고 쾌적)
# - 난이도: "상" (빨간색 마커 경고 - 좁고 복잡)
parking_lots_db = [
    {
        "id": 1,
        "prkplceNo": "PK-SEOUL-001",
        "prkplceNm": "강남역 제1공영주차장",
        "latitude": 37.4979,
        "longitude": 127.0292,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "하",
        "price_per_hour": 2000,
        "description": "넓고 쾌적한 지상 주차 공간으로 입출차 통로폭이 넓고 장애물이 없어 초보 운전자분들이 가장 편하게 이용할 수 있습니다.",
        "tags": [
            "초보 추천",
            "지상 평지",
            "진입 수월"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.4983,
            "lng": 127.0292,
            "title": "강남역 제1공영주차장 인근 스쿨존 어린이 통행로",
            "desc": "등하교 시간 초등학생 통행량이 급증하므로 시속 20km 이하로 감속 운행하십시오."
        }
    },
    {
        "id": 2,
        "prkplceNo": "PK-SEOUL-002",
        "prkplceNm": "강남역 제2공영주차장",
        "latitude": 37.498841,
        "longitude": 127.029002,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "중",
        "price_per_hour": 2400,
        "description": "오피스 상업 밀집지역 빌딩 지하 주차장으로 주차 구획은 표준 규격이나 기둥 사각지대가 존재하므로 서행하십시오.",
        "tags": [
            "지하 주차",
            "기둥 인근 서행",
            "주중 혼잡"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.499152,
            "lng": 127.029253,
            "title": "강남역 제2공영주차장 인근 이면도로 불법 주정차 구역",
            "desc": "이면도로 양측에 불법 주정차가 심하여 양방향 교행이 불가능하니 양보 운전하십시오."
        }
    },
    {
        "id": 3,
        "prkplceNo": "PK-SEOUL-003",
        "prkplceNm": "강남역 동측 노외주차장",
        "latitude": 37.499561,
        "longitude": 127.028025,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "상",
        "price_per_hour": 3000,
        "description": "진출입로 회전 구간과 램프폭이 다소 협소한 주차 빌딩입니다. 입출차 시 휠 긁힘과 범퍼 접촉에 특별히 유의해 주시기 바랍니다.",
        "tags": [
            "램프 협소",
            "급커브 주의",
            "출퇴근 혼잡"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.499646,
            "lng": 127.028416,
            "title": "강남역 동측 노외주차장 인근 사거리 꼬리물기 상습 구간",
            "desc": "신호 변경 시 꼬리물기 차량 및 무리한 진입 차량이 잦아 추돌 우려가 큽니다."
        }
    },
    {
        "id": 4,
        "prkplceNo": "PK-SEOUL-004",
        "prkplceNm": "강남역 서측 지하주차장",
        "latitude": 37.499599,
        "longitude": 127.026615,
        "prkcmprt": 120,
        "curParkCnt": 84,
        "difficulty": "하",
        "price_per_hour": 3500,
        "description": "도로변에 평행으로 주차하는 노상 구역입니다. 주행 중인 뒤쪽 차량들의 흐름을 보며 안전하게 진입을 시도하셔야 합니다.",
        "tags": [
            "평행 주차",
            "도로변 노상",
            "대기 정체"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.49942,
            "lng": 127.026973,
            "title": "강남역 서측 지하주차장 인근 배달 이륜차 돌발 출몰 지역",
            "desc": "골목 코너 사각지대에서 오토바이가 급제동 없이 불쑥 튀어나올 수 있으니 방어운전 요망."
        }
    },
    {
        "id": 5,
        "prkplceNo": "PK-SEOUL-005",
        "prkplceNm": "강남역 남측 노상주차장",
        "latitude": 37.498772,
        "longitude": 127.025417,
        "prkcmprt": 150,
        "curParkCnt": 112,
        "difficulty": "중",
        "price_per_hour": 2000,
        "description": "최신식 입체 주차타워로 차량용 엘리베이터 진입 시 타이어를 정렬하여 정교하게 조작해야 하며 출구 경사가 높은 편입니다.",
        "tags": [
            "주차타워",
            "넓은 진입로",
            "높은 출구 경사"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.498408,
            "lng": 127.025583,
            "title": "강남역 남측 노상주차장 인근 일방통행 역주행 주의 지점",
            "desc": "착오로 일방통행로에 진입하려는 역주행 차량이 존재할 수 있으니 표지판을 엄수하십시오."
        }
    },
    {
        "id": 6,
        "prkplceNo": "PK-SEOUL-006",
        "prkplceNm": "강남역 북측 주차타워",
        "latitude": 37.497331,
        "longitude": 127.025081,
        "prkcmprt": 180,
        "curParkCnt": 144,
        "difficulty": "상",
        "price_per_hour": 2400,
        "description": "장애물이나 벽면 충돌 우려가 전혀 없는 넓은 야외 노외주차장으로 전면 및 후진 주차 실습에 최적의 요건을 제공합니다.",
        "tags": [
            "야외 노외",
            "초보 환영",
            "넓은 구획"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.496943,
            "lng": 127.024982,
            "title": "강남역 북측 주차타워 인근 광역 버스 환승 정체 교차로",
            "desc": "대형 노선 버스들의 우회전 궤적이 넓어 주행 차량을 위협할 수 있으니 안전거리를 넓게 확보하십시오."
        }
    },
    {
        "id": 7,
        "prkplceNo": "PK-SEOUL-007",
        "prkplceNm": "강남역 역전 공영주차장",
        "latitude": 37.495898,
        "longitude": 127.025922,
        "prkcmprt": 200,
        "curParkCnt": 170,
        "difficulty": "하",
        "price_per_hour": 3000,
        "description": "상가 밀집 지역에 위치하여 주말 및 야간에 극도로 혼잡하며, 지하 램프 나선 코너가 좁아 기둥 사각지대에 주의해야 합니다.",
        "tags": [
            "나선형 램프",
            "만차 대기",
            "좁은 기둥"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.495658,
            "lng": 127.025602,
            "title": "강남역 역전 공영주차장 인근 택시 승강구역 차선 엉킴 지점",
            "desc": "픽업 및 대기 택시들이 하위 차선을 점유하여 급차선 변경 차량이 다수 발생합니다."
        }
    },
    {
        "id": 8,
        "prkplceNo": "PK-SEOUL-008",
        "prkplceNm": "강남역 중앙 주차타워",
        "latitude": 37.495202,
        "longitude": 127.027707,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "중",
        "price_per_hour": 3500,
        "description": "지상 단층 평면 주차장으로 앞뒤 주차 폭에 충분한 여유 공간이 있어 초보자가 대형 SUV나 승용차를 대기 수월합니다.",
        "tags": [
            "지상 노외",
            "초보 적극추천",
            "장애물 없음"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.495216,
            "lng": 127.027307,
            "title": "강남역 중앙 주차타워 인근 전통시장 입구 보행자 무단횡단",
            "desc": "유모차 및 고령의 보행자분들이 수시로 도로를 건너므로 시야 확보 및 상시 정지 준비 필수."
        }
    },
    {
        "id": 9,
        "prkplceNo": "PK-SEOUL-009",
        "prkplceNm": "강남역 야외 임시주차장",
        "latitude": 37.495709,
        "longitude": 127.029696,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "상",
        "price_per_hour": 2000,
        "description": "비즈니스 오피스 연계 주차장으로 주중 출퇴근 시간대에 다소 혼잡하지만 주차 규격선이 뚜렷하고 동선이 잘 정리되어 있습니다.",
        "tags": [
            "오피스 밀집",
            "표준 규격선",
            "수월한 출입"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.495971,
            "lng": 127.029394,
            "title": "강남역 야외 임시주차장 인근 지하차도 진출입로 병목 구간",
            "desc": "지하차도에서 지상으로 고속 합류하는 차량들의 돌출이 잦으니 비상등 점멸 대기하십시오."
        }
    },
    {
        "id": 10,
        "prkplceNo": "PK-SEOUL-010",
        "prkplceNm": "강남역 골목 노상주차장",
        "latitude": 37.49735,
        "longitude": 127.030946,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "하",
        "price_per_hour": 2400,
        "description": "한적하고 조용한 공원 옆 야외 주차장으로 주말 산책객 방문 시간대를 제외하면 상시 여유롭고 안전한 주차가 가능합니다.",
        "tags": [
            "공원 주차장",
            "지상 노외",
            "초보 추천"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.497744,
            "lng": 127.030875,
            "title": "강남역 골목 노상주차장 인근 화물 탑차 조업 및 하역 정차",
            "desc": "택배 차량 및 화물차가 주차장 램프 출구를 침범 정차하므로 넓은 사각지대를 조심하세요."
        }
    },
    {
        "id": 11,
        "prkplceNo": "PK-SEOUL-011",
        "prkplceNm": "역삼동 제1공영주차장",
        "latitude": 37.5008,
        "longitude": 127.0381,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "하",
        "price_per_hour": 2000,
        "description": "넓고 쾌적한 지상 주차 공간으로 입출차 통로폭이 넓고 장애물이 없어 초보 운전자분들이 가장 편하게 이용할 수 있습니다.",
        "tags": [
            "초보 추천",
            "지상 평지",
            "진입 수월"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.5012,
            "lng": 127.0381,
            "title": "역삼동 제1공영주차장 인근 스쿨존 어린이 통행로",
            "desc": "등하교 시간 초등학생 통행량이 급증하므로 시속 20km 이하로 감속 운행하십시오."
        }
    },
    {
        "id": 12,
        "prkplceNo": "PK-SEOUL-012",
        "prkplceNm": "역삼동 제2공영주차장",
        "latitude": 37.501741,
        "longitude": 127.037902,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "중",
        "price_per_hour": 2400,
        "description": "오피스 상업 밀집지역 빌딩 지하 주차장으로 주차 구획은 표준 규격이나 기둥 사각지대가 존재하므로 서행하십시오.",
        "tags": [
            "지하 주차",
            "기둥 인근 서행",
            "주중 혼잡"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.502052,
            "lng": 127.038153,
            "title": "역삼동 제2공영주차장 인근 이면도로 불법 주정차 구역",
            "desc": "이면도로 양측에 불법 주정차가 심하여 양방향 교행이 불가능하니 양보 운전하십시오."
        }
    },
    {
        "id": 13,
        "prkplceNo": "PK-SEOUL-013",
        "prkplceNm": "역삼동 동측 노외주차장",
        "latitude": 37.502461,
        "longitude": 127.036925,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "상",
        "price_per_hour": 3000,
        "description": "진출입로 회전 구간과 램프폭이 다소 협소한 주차 빌딩입니다. 입출차 시 휠 긁힘과 범퍼 접촉에 특별히 유의해 주시기 바랍니다.",
        "tags": [
            "램프 협소",
            "급커브 주의",
            "출퇴근 혼잡"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.502546,
            "lng": 127.037316,
            "title": "역삼동 동측 노외주차장 인근 사거리 꼬리물기 상습 구간",
            "desc": "신호 변경 시 꼬리물기 차량 및 무리한 진입 차량이 잦아 추돌 우려가 큽니다."
        }
    },
    {
        "id": 14,
        "prkplceNo": "PK-SEOUL-014",
        "prkplceNm": "역삼동 서측 지하주차장",
        "latitude": 37.502499,
        "longitude": 127.035515,
        "prkcmprt": 120,
        "curParkCnt": 84,
        "difficulty": "하",
        "price_per_hour": 3500,
        "description": "도로변에 평행으로 주차하는 노상 구역입니다. 주행 중인 뒤쪽 차량들의 흐름을 보며 안전하게 진입을 시도하셔야 합니다.",
        "tags": [
            "평행 주차",
            "도로변 노상",
            "대기 정체"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.50232,
            "lng": 127.035873,
            "title": "역삼동 서측 지하주차장 인근 배달 이륜차 돌발 출몰 지역",
            "desc": "골목 코너 사각지대에서 오토바이가 급제동 없이 불쑥 튀어나올 수 있으니 방어운전 요망."
        }
    },
    {
        "id": 15,
        "prkplceNo": "PK-SEOUL-015",
        "prkplceNm": "역삼동 남측 노상주차장",
        "latitude": 37.501672,
        "longitude": 127.034317,
        "prkcmprt": 150,
        "curParkCnt": 112,
        "difficulty": "중",
        "price_per_hour": 2000,
        "description": "최신식 입체 주차타워로 차량용 엘리베이터 진입 시 타이어를 정렬하여 정교하게 조작해야 하며 출구 경사가 높은 편입니다.",
        "tags": [
            "주차타워",
            "넓은 진입로",
            "높은 출구 경사"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.501308,
            "lng": 127.034483,
            "title": "역삼동 남측 노상주차장 인근 일방통행 역주행 주의 지점",
            "desc": "착오로 일방통행로에 진입하려는 역주행 차량이 존재할 수 있으니 표지판을 엄수하십시오."
        }
    },
    {
        "id": 16,
        "prkplceNo": "PK-SEOUL-016",
        "prkplceNm": "역삼동 북측 주차타워",
        "latitude": 37.500231,
        "longitude": 127.033981,
        "prkcmprt": 180,
        "curParkCnt": 144,
        "difficulty": "상",
        "price_per_hour": 2400,
        "description": "장애물이나 벽면 충돌 우려가 전혀 없는 넓은 야외 노외주차장으로 전면 및 후진 주차 실습에 최적의 요건을 제공합니다.",
        "tags": [
            "야외 노외",
            "초보 환영",
            "넓은 구획"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.499843,
            "lng": 127.033882,
            "title": "역삼동 북측 주차타워 인근 광역 버스 환승 정체 교차로",
            "desc": "대형 노선 버스들의 우회전 궤적이 넓어 주행 차량을 위협할 수 있으니 안전거리를 넓게 확보하십시오."
        }
    },
    {
        "id": 17,
        "prkplceNo": "PK-SEOUL-017",
        "prkplceNm": "역삼동 역전 공영주차장",
        "latitude": 37.498798,
        "longitude": 127.034822,
        "prkcmprt": 200,
        "curParkCnt": 170,
        "difficulty": "하",
        "price_per_hour": 3000,
        "description": "상가 밀집 지역에 위치하여 주말 및 야간에 극도로 혼잡하며, 지하 램프 나선 코너가 좁아 기둥 사각지대에 주의해야 합니다.",
        "tags": [
            "나선형 램프",
            "만차 대기",
            "좁은 기둥"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.498558,
            "lng": 127.034502,
            "title": "역삼동 역전 공영주차장 인근 택시 승강구역 차선 엉킴 지점",
            "desc": "픽업 및 대기 택시들이 하위 차선을 점유하여 급차선 변경 차량이 다수 발생합니다."
        }
    },
    {
        "id": 18,
        "prkplceNo": "PK-SEOUL-018",
        "prkplceNm": "역삼동 중앙 주차타워",
        "latitude": 37.498102,
        "longitude": 127.036607,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "중",
        "price_per_hour": 3500,
        "description": "지상 단층 평면 주차장으로 앞뒤 주차 폭에 충분한 여유 공간이 있어 초보자가 대형 SUV나 승용차를 대기 수월합니다.",
        "tags": [
            "지상 노외",
            "초보 적극추천",
            "장애물 없음"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.498116,
            "lng": 127.036207,
            "title": "역삼동 중앙 주차타워 인근 전통시장 입구 보행자 무단횡단",
            "desc": "유모차 및 고령의 보행자분들이 수시로 도로를 건너므로 시야 확보 및 상시 정지 준비 필수."
        }
    },
    {
        "id": 19,
        "prkplceNo": "PK-SEOUL-019",
        "prkplceNm": "역삼동 야외 임시주차장",
        "latitude": 37.498609,
        "longitude": 127.038596,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "상",
        "price_per_hour": 2000,
        "description": "비즈니스 오피스 연계 주차장으로 주중 출퇴근 시간대에 다소 혼잡하지만 주차 규격선이 뚜렷하고 동선이 잘 정리되어 있습니다.",
        "tags": [
            "오피스 밀집",
            "표준 규격선",
            "수월한 출입"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.498871,
            "lng": 127.038294,
            "title": "역삼동 야외 임시주차장 인근 지하차도 진출입로 병목 구간",
            "desc": "지하차도에서 지상으로 고속 합류하는 차량들의 돌출이 잦으니 비상등 점멸 대기하십시오."
        }
    },
    {
        "id": 20,
        "prkplceNo": "PK-SEOUL-020",
        "prkplceNm": "역삼동 골목 노상주차장",
        "latitude": 37.50025,
        "longitude": 127.039846,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "하",
        "price_per_hour": 2400,
        "description": "한적하고 조용한 공원 옆 야외 주차장으로 주말 산책객 방문 시간대를 제외하면 상시 여유롭고 안전한 주차가 가능합니다.",
        "tags": [
            "공원 주차장",
            "지상 노외",
            "초보 추천"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.500644,
            "lng": 127.039775,
            "title": "역삼동 골목 노상주차장 인근 화물 탑차 조업 및 하역 정차",
            "desc": "택배 차량 및 화물차가 주차장 램프 출구를 침범 정차하므로 넓은 사각지대를 조심하세요."
        }
    },
    {
        "id": 21,
        "prkplceNo": "PK-SEOUL-021",
        "prkplceNm": "홍대입구 제1공영주차장",
        "latitude": 37.5565,
        "longitude": 126.9254,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "하",
        "price_per_hour": 2000,
        "description": "넓고 쾌적한 지상 주차 공간으로 입출차 통로폭이 넓고 장애물이 없어 초보 운전자분들이 가장 편하게 이용할 수 있습니다.",
        "tags": [
            "초보 추천",
            "지상 평지",
            "진입 수월"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.5569,
            "lng": 126.9254,
            "title": "홍대입구 제1공영주차장 인근 스쿨존 어린이 통행로",
            "desc": "등하교 시간 초등학생 통행량이 급증하므로 시속 20km 이하로 감속 운행하십시오."
        }
    },
    {
        "id": 22,
        "prkplceNo": "PK-SEOUL-022",
        "prkplceNm": "홍대입구 제2공영주차장",
        "latitude": 37.557441,
        "longitude": 126.925202,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "중",
        "price_per_hour": 2400,
        "description": "오피스 상업 밀집지역 빌딩 지하 주차장으로 주차 구획은 표준 규격이나 기둥 사각지대가 존재하므로 서행하십시오.",
        "tags": [
            "지하 주차",
            "기둥 인근 서행",
            "주중 혼잡"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.557752,
            "lng": 126.925453,
            "title": "홍대입구 제2공영주차장 인근 이면도로 불법 주정차 구역",
            "desc": "이면도로 양측에 불법 주정차가 심하여 양방향 교행이 불가능하니 양보 운전하십시오."
        }
    },
    {
        "id": 23,
        "prkplceNo": "PK-SEOUL-023",
        "prkplceNm": "홍대입구 동측 노외주차장",
        "latitude": 37.558161,
        "longitude": 126.924225,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "상",
        "price_per_hour": 3000,
        "description": "진출입로 회전 구간과 램프폭이 다소 협소한 주차 빌딩입니다. 입출차 시 휠 긁힘과 범퍼 접촉에 특별히 유의해 주시기 바랍니다.",
        "tags": [
            "램프 협소",
            "급커브 주의",
            "출퇴근 혼잡"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.558246,
            "lng": 126.924616,
            "title": "홍대입구 동측 노외주차장 인근 사거리 꼬리물기 상습 구간",
            "desc": "신호 변경 시 꼬리물기 차량 및 무리한 진입 차량이 잦아 추돌 우려가 큽니다."
        }
    },
    {
        "id": 24,
        "prkplceNo": "PK-SEOUL-024",
        "prkplceNm": "홍대입구 서측 지하주차장",
        "latitude": 37.558199,
        "longitude": 126.922815,
        "prkcmprt": 120,
        "curParkCnt": 84,
        "difficulty": "하",
        "price_per_hour": 3500,
        "description": "도로변에 평행으로 주차하는 노상 구역입니다. 주행 중인 뒤쪽 차량들의 흐름을 보며 안전하게 진입을 시도하셔야 합니다.",
        "tags": [
            "평행 주차",
            "도로변 노상",
            "대기 정체"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.55802,
            "lng": 126.923173,
            "title": "홍대입구 서측 지하주차장 인근 배달 이륜차 돌발 출몰 지역",
            "desc": "골목 코너 사각지대에서 오토바이가 급제동 없이 불쑥 튀어나올 수 있으니 방어운전 요망."
        }
    },
    {
        "id": 25,
        "prkplceNo": "PK-SEOUL-025",
        "prkplceNm": "홍대입구 남측 노상주차장",
        "latitude": 37.557372,
        "longitude": 126.921617,
        "prkcmprt": 150,
        "curParkCnt": 112,
        "difficulty": "중",
        "price_per_hour": 2000,
        "description": "최신식 입체 주차타워로 차량용 엘리베이터 진입 시 타이어를 정렬하여 정교하게 조작해야 하며 출구 경사가 높은 편입니다.",
        "tags": [
            "주차타워",
            "넓은 진입로",
            "높은 출구 경사"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.557008,
            "lng": 126.921783,
            "title": "홍대입구 남측 노상주차장 인근 일방통행 역주행 주의 지점",
            "desc": "착오로 일방통행로에 진입하려는 역주행 차량이 존재할 수 있으니 표지판을 엄수하십시오."
        }
    },
    {
        "id": 26,
        "prkplceNo": "PK-SEOUL-026",
        "prkplceNm": "홍대입구 북측 주차타워",
        "latitude": 37.555931,
        "longitude": 126.921281,
        "prkcmprt": 180,
        "curParkCnt": 144,
        "difficulty": "상",
        "price_per_hour": 2400,
        "description": "장애물이나 벽면 충돌 우려가 전혀 없는 넓은 야외 노외주차장으로 전면 및 후진 주차 실습에 최적의 요건을 제공합니다.",
        "tags": [
            "야외 노외",
            "초보 환영",
            "넓은 구획"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.555543,
            "lng": 126.921182,
            "title": "홍대입구 북측 주차타워 인근 광역 버스 환승 정체 교차로",
            "desc": "대형 노선 버스들의 우회전 궤적이 넓어 주행 차량을 위협할 수 있으니 안전거리를 넓게 확보하십시오."
        }
    },
    {
        "id": 27,
        "prkplceNo": "PK-SEOUL-027",
        "prkplceNm": "홍대입구 역전 공영주차장",
        "latitude": 37.554498,
        "longitude": 126.922122,
        "prkcmprt": 200,
        "curParkCnt": 170,
        "difficulty": "하",
        "price_per_hour": 3000,
        "description": "상가 밀집 지역에 위치하여 주말 및 야간에 극도로 혼잡하며, 지하 램프 나선 코너가 좁아 기둥 사각지대에 주의해야 합니다.",
        "tags": [
            "나선형 램프",
            "만차 대기",
            "좁은 기둥"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.554258,
            "lng": 126.921802,
            "title": "홍대입구 역전 공영주차장 인근 택시 승강구역 차선 엉킴 지점",
            "desc": "픽업 및 대기 택시들이 하위 차선을 점유하여 급차선 변경 차량이 다수 발생합니다."
        }
    },
    {
        "id": 28,
        "prkplceNo": "PK-SEOUL-028",
        "prkplceNm": "홍대입구 중앙 주차타워",
        "latitude": 37.553802,
        "longitude": 126.923907,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "중",
        "price_per_hour": 3500,
        "description": "지상 단층 평면 주차장으로 앞뒤 주차 폭에 충분한 여유 공간이 있어 초보자가 대형 SUV나 승용차를 대기 수월합니다.",
        "tags": [
            "지상 노외",
            "초보 적극추천",
            "장애물 없음"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.553816,
            "lng": 126.923507,
            "title": "홍대입구 중앙 주차타워 인근 전통시장 입구 보행자 무단횡단",
            "desc": "유모차 및 고령의 보행자분들이 수시로 도로를 건너므로 시야 확보 및 상시 정지 준비 필수."
        }
    },
    {
        "id": 29,
        "prkplceNo": "PK-SEOUL-029",
        "prkplceNm": "홍대입구 야외 임시주차장",
        "latitude": 37.554309,
        "longitude": 126.925896,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "상",
        "price_per_hour": 2000,
        "description": "비즈니스 오피스 연계 주차장으로 주중 출퇴근 시간대에 다소 혼잡하지만 주차 규격선이 뚜렷하고 동선이 잘 정리되어 있습니다.",
        "tags": [
            "오피스 밀집",
            "표준 규격선",
            "수월한 출입"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.554571,
            "lng": 126.925594,
            "title": "홍대입구 야외 임시주차장 인근 지하차도 진출입로 병목 구간",
            "desc": "지하차도에서 지상으로 고속 합류하는 차량들의 돌출이 잦으니 비상등 점멸 대기하십시오."
        }
    },
    {
        "id": 30,
        "prkplceNo": "PK-SEOUL-030",
        "prkplceNm": "홍대입구 골목 노상주차장",
        "latitude": 37.55595,
        "longitude": 126.927146,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "하",
        "price_per_hour": 2400,
        "description": "한적하고 조용한 공원 옆 야외 주차장으로 주말 산책객 방문 시간대를 제외하면 상시 여유롭고 안전한 주차가 가능합니다.",
        "tags": [
            "공원 주차장",
            "지상 노외",
            "초보 추천"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.556344,
            "lng": 126.927075,
            "title": "홍대입구 골목 노상주차장 인근 화물 탑차 조업 및 하역 정차",
            "desc": "택배 차량 및 화물차가 주차장 램프 출구를 침범 정차하므로 넓은 사각지대를 조심하세요."
        }
    },
    {
        "id": 31,
        "prkplceNo": "PK-SEOUL-031",
        "prkplceNm": "서울역 제1공영주차장",
        "latitude": 37.5547,
        "longitude": 126.9723,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "하",
        "price_per_hour": 2000,
        "description": "넓고 쾌적한 지상 주차 공간으로 입출차 통로폭이 넓고 장애물이 없어 초보 운전자분들이 가장 편하게 이용할 수 있습니다.",
        "tags": [
            "초보 추천",
            "지상 평지",
            "진입 수월"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.5551,
            "lng": 126.9723,
            "title": "서울역 제1공영주차장 인근 스쿨존 어린이 통행로",
            "desc": "등하교 시간 초등학생 통행량이 급증하므로 시속 20km 이하로 감속 운행하십시오."
        }
    },
    {
        "id": 32,
        "prkplceNo": "PK-SEOUL-032",
        "prkplceNm": "서울역 제2공영주차장",
        "latitude": 37.555641,
        "longitude": 126.972102,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "중",
        "price_per_hour": 2400,
        "description": "오피스 상업 밀집지역 빌딩 지하 주차장으로 주차 구획은 표준 규격이나 기둥 사각지대가 존재하므로 서행하십시오.",
        "tags": [
            "지하 주차",
            "기둥 인근 서행",
            "주중 혼잡"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.555952,
            "lng": 126.972353,
            "title": "서울역 제2공영주차장 인근 이면도로 불법 주정차 구역",
            "desc": "이면도로 양측에 불법 주정차가 심하여 양방향 교행이 불가능하니 양보 운전하십시오."
        }
    },
    {
        "id": 33,
        "prkplceNo": "PK-SEOUL-033",
        "prkplceNm": "서울역 동측 노외주차장",
        "latitude": 37.556361,
        "longitude": 126.971125,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "상",
        "price_per_hour": 3000,
        "description": "진출입로 회전 구간과 램프폭이 다소 협소한 주차 빌딩입니다. 입출차 시 휠 긁힘과 범퍼 접촉에 특별히 유의해 주시기 바랍니다.",
        "tags": [
            "램프 협소",
            "급커브 주의",
            "출퇴근 혼잡"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.556446,
            "lng": 126.971516,
            "title": "서울역 동측 노외주차장 인근 사거리 꼬리물기 상습 구간",
            "desc": "신호 변경 시 꼬리물기 차량 및 무리한 진입 차량이 잦아 추돌 우려가 큽니다."
        }
    },
    {
        "id": 34,
        "prkplceNo": "PK-SEOUL-034",
        "prkplceNm": "서울역 서측 지하주차장",
        "latitude": 37.556399,
        "longitude": 126.969715,
        "prkcmprt": 120,
        "curParkCnt": 84,
        "difficulty": "하",
        "price_per_hour": 3500,
        "description": "도로변에 평행으로 주차하는 노상 구역입니다. 주행 중인 뒤쪽 차량들의 흐름을 보며 안전하게 진입을 시도하셔야 합니다.",
        "tags": [
            "평행 주차",
            "도로변 노상",
            "대기 정체"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.55622,
            "lng": 126.970073,
            "title": "서울역 서측 지하주차장 인근 배달 이륜차 돌발 출몰 지역",
            "desc": "골목 코너 사각지대에서 오토바이가 급제동 없이 불쑥 튀어나올 수 있으니 방어운전 요망."
        }
    },
    {
        "id": 35,
        "prkplceNo": "PK-SEOUL-035",
        "prkplceNm": "서울역 남측 노상주차장",
        "latitude": 37.555572,
        "longitude": 126.968517,
        "prkcmprt": 150,
        "curParkCnt": 112,
        "difficulty": "중",
        "price_per_hour": 2000,
        "description": "최신식 입체 주차타워로 차량용 엘리베이터 진입 시 타이어를 정렬하여 정교하게 조작해야 하며 출구 경사가 높은 편입니다.",
        "tags": [
            "주차타워",
            "넓은 진입로",
            "높은 출구 경사"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.555208,
            "lng": 126.968683,
            "title": "서울역 남측 노상주차장 인근 일방통행 역주행 주의 지점",
            "desc": "착오로 일방통행로에 진입하려는 역주행 차량이 존재할 수 있으니 표지판을 엄수하십시오."
        }
    },
    {
        "id": 36,
        "prkplceNo": "PK-SEOUL-036",
        "prkplceNm": "서울역 북측 주차타워",
        "latitude": 37.554131,
        "longitude": 126.968181,
        "prkcmprt": 180,
        "curParkCnt": 144,
        "difficulty": "상",
        "price_per_hour": 2400,
        "description": "장애물이나 벽면 충돌 우려가 전혀 없는 넓은 야외 노외주차장으로 전면 및 후진 주차 실습에 최적의 요건을 제공합니다.",
        "tags": [
            "야외 노외",
            "초보 환영",
            "넓은 구획"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.553743,
            "lng": 126.968082,
            "title": "서울역 북측 주차타워 인근 광역 버스 환승 정체 교차로",
            "desc": "대형 노선 버스들의 우회전 궤적이 넓어 주행 차량을 위협할 수 있으니 안전거리를 넓게 확보하십시오."
        }
    },
    {
        "id": 37,
        "prkplceNo": "PK-SEOUL-037",
        "prkplceNm": "서울역 역전 공영주차장",
        "latitude": 37.552698,
        "longitude": 126.969022,
        "prkcmprt": 200,
        "curParkCnt": 170,
        "difficulty": "하",
        "price_per_hour": 3000,
        "description": "상가 밀집 지역에 위치하여 주말 및 야간에 극도로 혼잡하며, 지하 램프 나선 코너가 좁아 기둥 사각지대에 주의해야 합니다.",
        "tags": [
            "나선형 램프",
            "만차 대기",
            "좁은 기둥"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.552458,
            "lng": 126.968702,
            "title": "서울역 역전 공영주차장 인근 택시 승강구역 차선 엉킴 지점",
            "desc": "픽업 및 대기 택시들이 하위 차선을 점유하여 급차선 변경 차량이 다수 발생합니다."
        }
    },
    {
        "id": 38,
        "prkplceNo": "PK-SEOUL-038",
        "prkplceNm": "서울역 중앙 주차타워",
        "latitude": 37.552002,
        "longitude": 126.970807,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "중",
        "price_per_hour": 3500,
        "description": "지상 단층 평면 주차장으로 앞뒤 주차 폭에 충분한 여유 공간이 있어 초보자가 대형 SUV나 승용차를 대기 수월합니다.",
        "tags": [
            "지상 노외",
            "초보 적극추천",
            "장애물 없음"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.552016,
            "lng": 126.970407,
            "title": "서울역 중앙 주차타워 인근 전통시장 입구 보행자 무단횡단",
            "desc": "유모차 및 고령의 보행자분들이 수시로 도로를 건너므로 시야 확보 및 상시 정지 준비 필수."
        }
    },
    {
        "id": 39,
        "prkplceNo": "PK-SEOUL-039",
        "prkplceNm": "서울역 야외 임시주차장",
        "latitude": 37.552509,
        "longitude": 126.972796,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "상",
        "price_per_hour": 2000,
        "description": "비즈니스 오피스 연계 주차장으로 주중 출퇴근 시간대에 다소 혼잡하지만 주차 규격선이 뚜렷하고 동선이 잘 정리되어 있습니다.",
        "tags": [
            "오피스 밀집",
            "표준 규격선",
            "수월한 출입"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.552771,
            "lng": 126.972494,
            "title": "서울역 야외 임시주차장 인근 지하차도 진출입로 병목 구간",
            "desc": "지하차도에서 지상으로 고속 합류하는 차량들의 돌출이 잦으니 비상등 점멸 대기하십시오."
        }
    },
    {
        "id": 40,
        "prkplceNo": "PK-SEOUL-040",
        "prkplceNm": "서울역 골목 노상주차장",
        "latitude": 37.55415,
        "longitude": 126.974046,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "하",
        "price_per_hour": 2400,
        "description": "한적하고 조용한 공원 옆 야외 주차장으로 주말 산책객 방문 시간대를 제외하면 상시 여유롭고 안전한 주차가 가능합니다.",
        "tags": [
            "공원 주차장",
            "지상 노외",
            "초보 추천"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.554544,
            "lng": 126.973975,
            "title": "서울역 골목 노상주차장 인근 화물 탑차 조업 및 하역 정차",
            "desc": "택배 차량 및 화물차가 주차장 램프 출구를 침범 정차하므로 넓은 사각지대를 조심하세요."
        }
    },
    {
        "id": 41,
        "prkplceNo": "PK-SEOUL-041",
        "prkplceNm": "인사동 제1공영주차장",
        "latitude": 37.5715,
        "longitude": 126.9881,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "하",
        "price_per_hour": 2000,
        "description": "넓고 쾌적한 지상 주차 공간으로 입출차 통로폭이 넓고 장애물이 없어 초보 운전자분들이 가장 편하게 이용할 수 있습니다.",
        "tags": [
            "초보 추천",
            "지상 평지",
            "진입 수월"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.5719,
            "lng": 126.9881,
            "title": "인사동 제1공영주차장 인근 스쿨존 어린이 통행로",
            "desc": "등하교 시간 초등학생 통행량이 급증하므로 시속 20km 이하로 감속 운행하십시오."
        }
    },
    {
        "id": 42,
        "prkplceNo": "PK-SEOUL-042",
        "prkplceNm": "인사동 제2공영주차장",
        "latitude": 37.572441,
        "longitude": 126.987902,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "중",
        "price_per_hour": 2400,
        "description": "오피스 상업 밀집지역 빌딩 지하 주차장으로 주차 구획은 표준 규격이나 기둥 사각지대가 존재하므로 서행하십시오.",
        "tags": [
            "지하 주차",
            "기둥 인근 서행",
            "주중 혼잡"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.572752,
            "lng": 126.988153,
            "title": "인사동 제2공영주차장 인근 이면도로 불법 주정차 구역",
            "desc": "이면도로 양측에 불법 주정차가 심하여 양방향 교행이 불가능하니 양보 운전하십시오."
        }
    },
    {
        "id": 43,
        "prkplceNo": "PK-SEOUL-043",
        "prkplceNm": "인사동 동측 노외주차장",
        "latitude": 37.573161,
        "longitude": 126.986925,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "상",
        "price_per_hour": 3000,
        "description": "진출입로 회전 구간과 램프폭이 다소 협소한 주차 빌딩입니다. 입출차 시 휠 긁힘과 범퍼 접촉에 특별히 유의해 주시기 바랍니다.",
        "tags": [
            "램프 협소",
            "급커브 주의",
            "출퇴근 혼잡"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.573246,
            "lng": 126.987316,
            "title": "인사동 동측 노외주차장 인근 사거리 꼬리물기 상습 구간",
            "desc": "신호 변경 시 꼬리물기 차량 및 무리한 진입 차량이 잦아 추돌 우려가 큽니다."
        }
    },
    {
        "id": 44,
        "prkplceNo": "PK-SEOUL-044",
        "prkplceNm": "인사동 서측 지하주차장",
        "latitude": 37.573199,
        "longitude": 126.985515,
        "prkcmprt": 120,
        "curParkCnt": 84,
        "difficulty": "하",
        "price_per_hour": 3500,
        "description": "도로변에 평행으로 주차하는 노상 구역입니다. 주행 중인 뒤쪽 차량들의 흐름을 보며 안전하게 진입을 시도하셔야 합니다.",
        "tags": [
            "평행 주차",
            "도로변 노상",
            "대기 정체"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.57302,
            "lng": 126.985873,
            "title": "인사동 서측 지하주차장 인근 배달 이륜차 돌발 출몰 지역",
            "desc": "골목 코너 사각지대에서 오토바이가 급제동 없이 불쑥 튀어나올 수 있으니 방어운전 요망."
        }
    },
    {
        "id": 45,
        "prkplceNo": "PK-SEOUL-045",
        "prkplceNm": "인사동 남측 노상주차장",
        "latitude": 37.572372,
        "longitude": 126.984317,
        "prkcmprt": 150,
        "curParkCnt": 112,
        "difficulty": "중",
        "price_per_hour": 2000,
        "description": "최신식 입체 주차타워로 차량용 엘리베이터 진입 시 타이어를 정렬하여 정교하게 조작해야 하며 출구 경사가 높은 편입니다.",
        "tags": [
            "주차타워",
            "넓은 진입로",
            "높은 출구 경사"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.572008,
            "lng": 126.984483,
            "title": "인사동 남측 노상주차장 인근 일방통행 역주행 주의 지점",
            "desc": "착오로 일방통행로에 진입하려는 역주행 차량이 존재할 수 있으니 표지판을 엄수하십시오."
        }
    },
    {
        "id": 46,
        "prkplceNo": "PK-SEOUL-046",
        "prkplceNm": "인사동 북측 주차타워",
        "latitude": 37.570931,
        "longitude": 126.983981,
        "prkcmprt": 180,
        "curParkCnt": 144,
        "difficulty": "상",
        "price_per_hour": 2400,
        "description": "장애물이나 벽면 충돌 우려가 전혀 없는 넓은 야외 노외주차장으로 전면 및 후진 주차 실습에 최적의 요건을 제공합니다.",
        "tags": [
            "야외 노외",
            "초보 환영",
            "넓은 구획"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.570543,
            "lng": 126.983882,
            "title": "인사동 북측 주차타워 인근 광역 버스 환승 정체 교차로",
            "desc": "대형 노선 버스들의 우회전 궤적이 넓어 주행 차량을 위협할 수 있으니 안전거리를 넓게 확보하십시오."
        }
    },
    {
        "id": 47,
        "prkplceNo": "PK-SEOUL-047",
        "prkplceNm": "인사동 역전 공영주차장",
        "latitude": 37.569498,
        "longitude": 126.984822,
        "prkcmprt": 200,
        "curParkCnt": 170,
        "difficulty": "하",
        "price_per_hour": 3000,
        "description": "상가 밀집 지역에 위치하여 주말 및 야간에 극도로 혼잡하며, 지하 램프 나선 코너가 좁아 기둥 사각지대에 주의해야 합니다.",
        "tags": [
            "나선형 램프",
            "만차 대기",
            "좁은 기둥"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.569258,
            "lng": 126.984502,
            "title": "인사동 역전 공영주차장 인근 택시 승강구역 차선 엉킴 지점",
            "desc": "픽업 및 대기 택시들이 하위 차선을 점유하여 급차선 변경 차량이 다수 발생합니다."
        }
    },
    {
        "id": 48,
        "prkplceNo": "PK-SEOUL-048",
        "prkplceNm": "인사동 중앙 주차타워",
        "latitude": 37.568802,
        "longitude": 126.986607,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "중",
        "price_per_hour": 3500,
        "description": "지상 단층 평면 주차장으로 앞뒤 주차 폭에 충분한 여유 공간이 있어 초보자가 대형 SUV나 승용차를 대기 수월합니다.",
        "tags": [
            "지상 노외",
            "초보 적극추천",
            "장애물 없음"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.568816,
            "lng": 126.986207,
            "title": "인사동 중앙 주차타워 인근 전통시장 입구 보행자 무단횡단",
            "desc": "유모차 및 고령의 보행자분들이 수시로 도로를 건너므로 시야 확보 및 상시 정지 준비 필수."
        }
    },
    {
        "id": 49,
        "prkplceNo": "PK-SEOUL-049",
        "prkplceNm": "인사동 야외 임시주차장",
        "latitude": 37.569309,
        "longitude": 126.988596,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "상",
        "price_per_hour": 2000,
        "description": "비즈니스 오피스 연계 주차장으로 주중 출퇴근 시간대에 다소 혼잡하지만 주차 규격선이 뚜렷하고 동선이 잘 정리되어 있습니다.",
        "tags": [
            "오피스 밀집",
            "표준 규격선",
            "수월한 출입"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.569571,
            "lng": 126.988294,
            "title": "인사동 야외 임시주차장 인근 지하차도 진출입로 병목 구간",
            "desc": "지하차도에서 지상으로 고속 합류하는 차량들의 돌출이 잦으니 비상등 점멸 대기하십시오."
        }
    },
    {
        "id": 50,
        "prkplceNo": "PK-SEOUL-050",
        "prkplceNm": "인사동 골목 노상주차장",
        "latitude": 37.57095,
        "longitude": 126.989846,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "하",
        "price_per_hour": 2400,
        "description": "한적하고 조용한 공원 옆 야외 주차장으로 주말 산책객 방문 시간대를 제외하면 상시 여유롭고 안전한 주차가 가능합니다.",
        "tags": [
            "공원 주차장",
            "지상 노외",
            "초보 추천"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.571344,
            "lng": 126.989775,
            "title": "인사동 골목 노상주차장 인근 화물 탑차 조업 및 하역 정차",
            "desc": "택배 차량 및 화물차가 주차장 램프 출구를 침범 정차하므로 넓은 사각지대를 조심하세요."
        }
    },
    {
        "id": 51,
        "prkplceNo": "PK-SEOUL-051",
        "prkplceNm": "여의도 제1공영주차장",
        "latitude": 37.5215,
        "longitude": 126.9258,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "하",
        "price_per_hour": 2000,
        "description": "넓고 쾌적한 지상 주차 공간으로 입출차 통로폭이 넓고 장애물이 없어 초보 운전자분들이 가장 편하게 이용할 수 있습니다.",
        "tags": [
            "초보 추천",
            "지상 평지",
            "진입 수월"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.5219,
            "lng": 126.9258,
            "title": "여의도 제1공영주차장 인근 스쿨존 어린이 통행로",
            "desc": "등하교 시간 초등학생 통행량이 급증하므로 시속 20km 이하로 감속 운행하십시오."
        }
    },
    {
        "id": 52,
        "prkplceNo": "PK-SEOUL-052",
        "prkplceNm": "여의도 제2공영주차장",
        "latitude": 37.522441,
        "longitude": 126.925602,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "중",
        "price_per_hour": 2400,
        "description": "오피스 상업 밀집지역 빌딩 지하 주차장으로 주차 구획은 표준 규격이나 기둥 사각지대가 존재하므로 서행하십시오.",
        "tags": [
            "지하 주차",
            "기둥 인근 서행",
            "주중 혼잡"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.522752,
            "lng": 126.925853,
            "title": "여의도 제2공영주차장 인근 이면도로 불법 주정차 구역",
            "desc": "이면도로 양측에 불법 주정차가 심하여 양방향 교행이 불가능하니 양보 운전하십시오."
        }
    },
    {
        "id": 53,
        "prkplceNo": "PK-SEOUL-053",
        "prkplceNm": "여의도 동측 노외주차장",
        "latitude": 37.523161,
        "longitude": 126.924625,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "상",
        "price_per_hour": 3000,
        "description": "진출입로 회전 구간과 램프폭이 다소 협소한 주차 빌딩입니다. 입출차 시 휠 긁힘과 범퍼 접촉에 특별히 유의해 주시기 바랍니다.",
        "tags": [
            "램프 협소",
            "급커브 주의",
            "출퇴근 혼잡"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.523246,
            "lng": 126.925016,
            "title": "여의도 동측 노외주차장 인근 사거리 꼬리물기 상습 구간",
            "desc": "신호 변경 시 꼬리물기 차량 및 무리한 진입 차량이 잦아 추돌 우려가 큽니다."
        }
    },
    {
        "id": 54,
        "prkplceNo": "PK-SEOUL-054",
        "prkplceNm": "여의도 서측 지하주차장",
        "latitude": 37.523199,
        "longitude": 126.923215,
        "prkcmprt": 120,
        "curParkCnt": 84,
        "difficulty": "하",
        "price_per_hour": 3500,
        "description": "도로변에 평행으로 주차하는 노상 구역입니다. 주행 중인 뒤쪽 차량들의 흐름을 보며 안전하게 진입을 시도하셔야 합니다.",
        "tags": [
            "평행 주차",
            "도로변 노상",
            "대기 정체"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.52302,
            "lng": 126.923573,
            "title": "여의도 서측 지하주차장 인근 배달 이륜차 돌발 출몰 지역",
            "desc": "골목 코너 사각지대에서 오토바이가 급제동 없이 불쑥 튀어나올 수 있으니 방어운전 요망."
        }
    },
    {
        "id": 55,
        "prkplceNo": "PK-SEOUL-055",
        "prkplceNm": "여의도 남측 노상주차장",
        "latitude": 37.522372,
        "longitude": 126.922017,
        "prkcmprt": 150,
        "curParkCnt": 112,
        "difficulty": "중",
        "price_per_hour": 2000,
        "description": "최신식 입체 주차타워로 차량용 엘리베이터 진입 시 타이어를 정렬하여 정교하게 조작해야 하며 출구 경사가 높은 편입니다.",
        "tags": [
            "주차타워",
            "넓은 진입로",
            "높은 출구 경사"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.522008,
            "lng": 126.922183,
            "title": "여의도 남측 노상주차장 인근 일방통행 역주행 주의 지점",
            "desc": "착오로 일방통행로에 진입하려는 역주행 차량이 존재할 수 있으니 표지판을 엄수하십시오."
        }
    },
    {
        "id": 56,
        "prkplceNo": "PK-SEOUL-056",
        "prkplceNm": "여의도 북측 주차타워",
        "latitude": 37.520931,
        "longitude": 126.921681,
        "prkcmprt": 180,
        "curParkCnt": 144,
        "difficulty": "상",
        "price_per_hour": 2400,
        "description": "장애물이나 벽면 충돌 우려가 전혀 없는 넓은 야외 노외주차장으로 전면 및 후진 주차 실습에 최적의 요건을 제공합니다.",
        "tags": [
            "야외 노외",
            "초보 환영",
            "넓은 구획"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.520543,
            "lng": 126.921582,
            "title": "여의도 북측 주차타워 인근 광역 버스 환승 정체 교차로",
            "desc": "대형 노선 버스들의 우회전 궤적이 넓어 주행 차량을 위협할 수 있으니 안전거리를 넓게 확보하십시오."
        }
    },
    {
        "id": 57,
        "prkplceNo": "PK-SEOUL-057",
        "prkplceNm": "여의도 역전 공영주차장",
        "latitude": 37.519498,
        "longitude": 126.922522,
        "prkcmprt": 200,
        "curParkCnt": 170,
        "difficulty": "하",
        "price_per_hour": 3000,
        "description": "상가 밀집 지역에 위치하여 주말 및 야간에 극도로 혼잡하며, 지하 램프 나선 코너가 좁아 기둥 사각지대에 주의해야 합니다.",
        "tags": [
            "나선형 램프",
            "만차 대기",
            "좁은 기둥"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.519258,
            "lng": 126.922202,
            "title": "여의도 역전 공영주차장 인근 택시 승강구역 차선 엉킴 지점",
            "desc": "픽업 및 대기 택시들이 하위 차선을 점유하여 급차선 변경 차량이 다수 발생합니다."
        }
    },
    {
        "id": 58,
        "prkplceNo": "PK-SEOUL-058",
        "prkplceNm": "여의도 중앙 주차타워",
        "latitude": 37.518802,
        "longitude": 126.924307,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "중",
        "price_per_hour": 3500,
        "description": "지상 단층 평면 주차장으로 앞뒤 주차 폭에 충분한 여유 공간이 있어 초보자가 대형 SUV나 승용차를 대기 수월합니다.",
        "tags": [
            "지상 노외",
            "초보 적극추천",
            "장애물 없음"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.518816,
            "lng": 126.923907,
            "title": "여의도 중앙 주차타워 인근 전통시장 입구 보행자 무단횡단",
            "desc": "유모차 및 고령의 보행자분들이 수시로 도로를 건너므로 시야 확보 및 상시 정지 준비 필수."
        }
    },
    {
        "id": 59,
        "prkplceNo": "PK-SEOUL-059",
        "prkplceNm": "여의도 야외 임시주차장",
        "latitude": 37.519309,
        "longitude": 126.926296,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "상",
        "price_per_hour": 2000,
        "description": "비즈니스 오피스 연계 주차장으로 주중 출퇴근 시간대에 다소 혼잡하지만 주차 규격선이 뚜렷하고 동선이 잘 정리되어 있습니다.",
        "tags": [
            "오피스 밀집",
            "표준 규격선",
            "수월한 출입"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.519571,
            "lng": 126.925994,
            "title": "여의도 야외 임시주차장 인근 지하차도 진출입로 병목 구간",
            "desc": "지하차도에서 지상으로 고속 합류하는 차량들의 돌출이 잦으니 비상등 점멸 대기하십시오."
        }
    },
    {
        "id": 60,
        "prkplceNo": "PK-SEOUL-060",
        "prkplceNm": "여의도 골목 노상주차장",
        "latitude": 37.52095,
        "longitude": 126.927546,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "하",
        "price_per_hour": 2400,
        "description": "한적하고 조용한 공원 옆 야외 주차장으로 주말 산책객 방문 시간대를 제외하면 상시 여유롭고 안전한 주차가 가능합니다.",
        "tags": [
            "공원 주차장",
            "지상 노외",
            "초보 추천"
        ],
        "region": "서울",
        "dangerZone": {
            "lat": 37.521344,
            "lng": 126.927475,
            "title": "여의도 골목 노상주차장 인근 화물 탑차 조업 및 하역 정차",
            "desc": "택배 차량 및 화물차가 주차장 램프 출구를 침범 정차하므로 넓은 사각지대를 조심하세요."
        }
    },
    {
        "id": 61,
        "prkplceNo": "PK-CHANGWON-001",
        "prkplceNm": "창원대 정문 주차장",
        "latitude": 35.2415,
        "longitude": 128.6818,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "하",
        "price_per_hour": 1000,
        "description": "넓고 쾌적한 지상 주차 공간으로 입출차 통로폭이 넓고 장애물이 없어 초보 운전자분들이 가장 편하게 이용할 수 있습니다.",
        "tags": [
            "초보 추천",
            "지상 평지",
            "진입 수월"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.2419,
            "lng": 128.6818,
            "title": "창원대 정문 주차장 인근 스쿨존 어린이 통행로",
            "desc": "등하교 시간 초등학생 통행량이 급증하므로 시속 20km 이하로 감속 운행하십시오."
        }
    },
    {
        "id": 62,
        "prkplceNo": "PK-CHANGWON-002",
        "prkplceNm": "창원대 도서관 주차장",
        "latitude": 35.246,
        "longitude": 128.6895,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "중",
        "price_per_hour": 1000,
        "description": "오피스 상업 밀집지역 빌딩 지하 주차장으로 주차 구획은 표준 규격이나 기둥 사각지대가 존재하므로 서행하십시오.",
        "tags": [
            "지하 주차",
            "기둥 인근 서행",
            "주중 혼잡"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.246311,
            "lng": 128.689751,
            "title": "창원대 도서관 주차장 인근 이면도로 불법 주정차 구역",
            "desc": "이면도로 양측에 불법 주정차가 심하여 양방향 교행이 불가능하니 양보 운전하십시오."
        }
    },
    {
        "id": 63,
        "prkplceNo": "PK-CHANGWON-003",
        "prkplceNm": "창원대 체육관 주차장",
        "latitude": 35.244,
        "longitude": 128.6922,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "상",
        "price_per_hour": 1000,
        "description": "진출입로 회전 구간과 램프폭이 다소 협소한 주차 빌딩입니다. 입출차 시 휠 긁힘과 범퍼 접촉에 특별히 유의해 주시기 바랍니다.",
        "tags": [
            "램프 협소",
            "급커브 주의",
            "출퇴근 혼잡"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.244085,
            "lng": 128.692591,
            "title": "창원대 체육관 주차장 인근 사거리 꼬리물기 상습 구간",
            "desc": "신호 변경 시 꼬리물기 차량 및 무리한 진입 차량이 잦아 추돌 우려가 큽니다."
        }
    },
    {
        "id": 64,
        "prkplceNo": "PK-CHANGWON-004",
        "prkplceNm": "창원대 운동장 주차장",
        "latitude": 35.2415,
        "longitude": 128.6925,
        "prkcmprt": 120,
        "curParkCnt": 84,
        "difficulty": "하",
        "price_per_hour": 1000,
        "description": "도로변에 평행으로 주차하는 노상 구역입니다. 주행 중인 뒤쪽 차량들의 흐름을 보며 안전하게 진입을 시도하셔야 합니다.",
        "tags": [
            "평행 주차",
            "도로변 노상",
            "대기 정체"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.241321,
            "lng": 128.692858,
            "title": "창원대 운동장 주차장 인근 배달 이륜차 돌발 출몰 지역",
            "desc": "골목 코너 사각지대에서 오토바이가 급제동 없이 불쑥 튀어나올 수 있으니 방어운전 요망."
        }
    },
    {
        "id": 65,
        "prkplceNo": "PK-CHANGWON-005",
        "prkplceNm": "창원대 대학본부 주차장",
        "latitude": 35.2455,
        "longitude": 128.6872,
        "prkcmprt": 150,
        "curParkCnt": 112,
        "difficulty": "중",
        "price_per_hour": 1000,
        "description": "최신식 입체 주차타워로 차량용 엘리베이터 진입 시 타이어를 정렬하여 정교하게 조작해야 하며 출구 경사가 높은 편입니다.",
        "tags": [
            "주차타워",
            "넓은 진입로",
            "높은 출구 경사"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.245136,
            "lng": 128.687366,
            "title": "창원대 대학본부 주차장 인근 일방통행 역주행 주의 지점",
            "desc": "착오로 일방통행로에 진입하려는 역주행 차량이 존재할 수 있으니 표지판을 엄수하십시오."
        }
    },
    {
        "id": 66,
        "prkplceNo": "PK-CHANGWON-006",
        "prkplceNm": "창원대 공과대학 주차장",
        "latitude": 35.2465,
        "longitude": 128.693,
        "prkcmprt": 180,
        "curParkCnt": 144,
        "difficulty": "상",
        "price_per_hour": 1000,
        "description": "장애물이나 벽면 충돌 우려가 전혀 없는 넓은 야외 노외주차장으로 전면 및 후진 주차 실습에 최적의 요건을 제공합니다.",
        "tags": [
            "야외 노외",
            "초보 환영",
            "넓은 구획"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.246112,
            "lng": 128.692901,
            "title": "창원대 공과대학 주차장 인근 광역 버스 환승 정체 교차로",
            "desc": "대형 노선 버스들의 우회전 궤적이 넓어 주행 차량을 위협할 수 있으니 안전거리를 넓게 확보하십시오."
        }
    },
    {
        "id": 67,
        "prkplceNo": "PK-CHANGWON-007",
        "prkplceNm": "창원대 학생회관 주차장",
        "latitude": 35.2435,
        "longitude": 128.688,
        "prkcmprt": 200,
        "curParkCnt": 170,
        "difficulty": "하",
        "price_per_hour": 1000,
        "description": "상가 밀집 지역에 위치하여 주말 및 야간에 극도로 혼잡하며, 지하 램프 나선 코너가 좁아 기둥 사각지대에 주의해야 합니다.",
        "tags": [
            "나선형 램프",
            "만차 대기",
            "좁은 기둥"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.24326,
            "lng": 128.68768,
            "title": "창원대 학생회관 주차장 인근 택시 승강구역 차선 엉킴 지점",
            "desc": "픽업 및 대기 택시들이 하위 차선을 점유하여 급차선 변경 차량이 다수 발생합니다."
        }
    },
    {
        "id": 68,
        "prkplceNo": "PK-CHANGWON-008",
        "prkplceNm": "창원대 예술대학 주차장",
        "latitude": 35.241,
        "longitude": 128.6885,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "중",
        "price_per_hour": 1000,
        "description": "지상 단층 평면 주차장으로 앞뒤 주차 폭에 충분한 여유 공간이 있어 초보자가 대형 SUV나 승용차를 대기 수월합니다.",
        "tags": [
            "지상 노외",
            "초보 적극추천",
            "장애물 없음"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.241014,
            "lng": 128.6881,
            "title": "창원대 예술대학 주차장 인근 전통시장 입구 보행자 무단횡단",
            "desc": "유모차 및 고령의 보행자분들이 수시로 도로를 건너므로 시야 확보 및 상시 정지 준비 필수."
        }
    },
    {
        "id": 69,
        "prkplceNo": "PK-CHANGWON-009",
        "prkplceNm": "창원대 인문대학 주차장",
        "latitude": 35.2452,
        "longitude": 128.6917,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "상",
        "price_per_hour": 1000,
        "description": "비즈니스 오피스 연계 주차장으로 주중 출퇴근 시간대에 다소 혼잡하지만 주차 규격선이 뚜렷하고 동선이 잘 정리되어 있습니다.",
        "tags": [
            "오피스 밀집",
            "표준 규격선",
            "수월한 출입"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.245462,
            "lng": 128.691398,
            "title": "창원대 인문대학 주차장 인근 지하차도 진출입로 병목 구간",
            "desc": "지하차도에서 지상으로 고속 합류하는 차량들의 돌출이 잦으니 비상등 점멸 대기하십시오."
        }
    },
    {
        "id": 70,
        "prkplceNo": "PK-CHANGWON-010",
        "prkplceNm": "창원대 종합교육관 주차장",
        "latitude": 35.2425,
        "longitude": 128.6865,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "하",
        "price_per_hour": 1000,
        "description": "한적하고 조용한 공원 옆 야외 주차장으로 주말 산책객 방문 시간대를 제외하면 상시 여유롭고 안전한 주차가 가능합니다.",
        "tags": [
            "공원 주차장",
            "지상 노외",
            "초보 추천"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.242894,
            "lng": 128.686429,
            "title": "창원대 종합교육관 주차장 인근 화물 탑차 조업 및 하역 정차",
            "desc": "택배 차량 및 화물차가 주차장 램프 출구를 침범 정차하므로 넓은 사각지대를 조심하세요."
        }
    },
    {
        "id": 71,
        "prkplceNo": "PK-CHANGWON-011",
        "prkplceNm": "경남대 정문 주차장",
        "latitude": 35.1834,
        "longitude": 128.5572,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "하",
        "price_per_hour": 1000,
        "description": "넓고 쾌적한 지상 주차 공간으로 입출차 통로폭이 넓고 장애물이 없어 초보 운전자분들이 가장 편하게 이용할 수 있습니다.",
        "tags": [
            "초보 추천",
            "지상 평지",
            "진입 수월"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.1838,
            "lng": 128.5572,
            "title": "경남대 정문 주차장 인근 스쿨존 어린이 통행로",
            "desc": "등하교 시간 초등학생 통행량이 급증하므로 시속 20km 이하로 감속 운행하십시오."
        }
    },
    {
        "id": 72,
        "prkplceNo": "PK-CHANGWON-012",
        "prkplceNm": "경남대 본관 주차장",
        "latitude": 35.1802,
        "longitude": 128.5522,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "중",
        "price_per_hour": 1000,
        "description": "오피스 상업 밀집지역 빌딩 지하 주차장으로 주차 구획은 표준 규격이나 기둥 사각지대가 존재하므로 서행하십시오.",
        "tags": [
            "지하 주차",
            "기둥 인근 서행",
            "주중 혼잡"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.180511,
            "lng": 128.552451,
            "title": "경남대 본관 주차장 인근 이면도로 불법 주정차 구역",
            "desc": "이면도로 양측에 불법 주정차가 심하여 양방향 교행이 불가능하니 양보 운전하십시오."
        }
    },
    {
        "id": 73,
        "prkplceNo": "PK-CHANGWON-013",
        "prkplceNm": "경남대 한마관 주차장",
        "latitude": 35.1822,
        "longitude": 128.5542,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "상",
        "price_per_hour": 1000,
        "description": "진출입로 회전 구간과 램프폭이 다소 협소한 주차 빌딩입니다. 입출차 시 휠 긁힘과 범퍼 접촉에 특별히 유의해 주시기 바랍니다.",
        "tags": [
            "램프 협소",
            "급커브 주의",
            "출퇴근 혼잡"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.182285,
            "lng": 128.554591,
            "title": "경남대 한마관 주차장 인근 사거리 꼬리물기 상습 구간",
            "desc": "신호 변경 시 꼬리물기 차량 및 무리한 진입 차량이 잦아 추돌 우려가 큽니다."
        }
    },
    {
        "id": 74,
        "prkplceNo": "PK-CHANGWON-014",
        "prkplceNm": "경남대 중앙도서관 주차장",
        "latitude": 35.1815,
        "longitude": 128.5532,
        "prkcmprt": 120,
        "curParkCnt": 84,
        "difficulty": "하",
        "price_per_hour": 1000,
        "description": "도로변에 평행으로 주차하는 노상 구역입니다. 주행 중인 뒤쪽 차량들의 흐름을 보며 안전하게 진입을 시도하셔야 합니다.",
        "tags": [
            "평행 주차",
            "도로변 노상",
            "대기 정체"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.181321,
            "lng": 128.553558,
            "title": "경남대 중앙도서관 주차장 인근 배달 이륜차 돌발 출몰 지역",
            "desc": "골목 코너 사각지대에서 오토바이가 급제동 없이 불쑥 튀어나올 수 있으니 방어운전 요망."
        }
    },
    {
        "id": 75,
        "prkplceNo": "PK-CHANGWON-015",
        "prkplceNm": "경남대 창조관 주차장",
        "latitude": 35.1842,
        "longitude": 128.5555,
        "prkcmprt": 150,
        "curParkCnt": 112,
        "difficulty": "중",
        "price_per_hour": 1000,
        "description": "최신식 입체 주차타워로 차량용 엘리베이터 진입 시 타이어를 정렬하여 정교하게 조작해야 하며 출구 경사가 높은 편입니다.",
        "tags": [
            "주차타워",
            "넓은 진입로",
            "높은 출구 경사"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.183836,
            "lng": 128.555666,
            "title": "경남대 창조관 주차장 인근 일방통행 역주행 주의 지점",
            "desc": "착오로 일방통행로에 진입하려는 역주행 차량이 존재할 수 있으니 표지판을 엄수하십시오."
        }
    },
    {
        "id": 76,
        "prkplceNo": "PK-CHANGWON-016",
        "prkplceNm": "경남대 제1공학관 주차장",
        "latitude": 35.1788,
        "longitude": 128.5515,
        "prkcmprt": 180,
        "curParkCnt": 144,
        "difficulty": "상",
        "price_per_hour": 1000,
        "description": "장애물이나 벽면 충돌 우려가 전혀 없는 넓은 야외 노외주차장으로 전면 및 후진 주차 실습에 최적의 요건을 제공합니다.",
        "tags": [
            "야외 노외",
            "초보 환영",
            "넓은 구획"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.178412,
            "lng": 128.551401,
            "title": "경남대 제1공학관 주차장 인근 광역 버스 환승 정체 교차로",
            "desc": "대형 노선 버스들의 우회전 궤적이 넓어 주행 차량을 위협할 수 있으니 안전거리를 넓게 확보하십시오."
        }
    },
    {
        "id": 77,
        "prkplceNo": "PK-CHANGWON-017",
        "prkplceNm": "경남대 체육관 주차장",
        "latitude": 35.1808,
        "longitude": 128.5552,
        "prkcmprt": 200,
        "curParkCnt": 170,
        "difficulty": "하",
        "price_per_hour": 1000,
        "description": "상가 밀집 지역에 위치하여 주말 및 야간에 극도로 혼잡하며, 지하 램프 나선 코너가 좁아 기둥 사각지대에 주의해야 합니다.",
        "tags": [
            "나선형 램프",
            "만차 대기",
            "좁은 기둥"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.18056,
            "lng": 128.55488,
            "title": "경남대 체육관 주차장 인근 택시 승강구역 차선 엉킴 지점",
            "desc": "픽업 및 대기 택시들이 하위 차선을 점유하여 급차선 변경 차량이 다수 발생합니다."
        }
    },
    {
        "id": 78,
        "prkplceNo": "PK-CHANGWON-018",
        "prkplceNm": "경남대 인문관 주차장",
        "latitude": 35.1828,
        "longitude": 128.5562,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "중",
        "price_per_hour": 1000,
        "description": "지상 단층 평면 주차장으로 앞뒤 주차 폭에 충분한 여유 공간이 있어 초보자가 대형 SUV나 승용차를 대기 수월합니다.",
        "tags": [
            "지상 노외",
            "초보 적극추천",
            "장애물 없음"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.182814,
            "lng": 128.5558,
            "title": "경남대 인문관 주차장 인근 전통시장 입구 보행자 무단횡단",
            "desc": "유모차 및 고령의 보행자분들이 수시로 도로를 건너므로 시야 확보 및 상시 정지 준비 필수."
        }
    },
    {
        "id": 79,
        "prkplceNo": "PK-CHANGWON-019",
        "prkplceNm": "경남대 미술관 주차장",
        "latitude": 35.1795,
        "longitude": 128.5535,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "상",
        "price_per_hour": 1000,
        "description": "비즈니스 오피스 연계 주차장으로 주중 출퇴근 시간대에 다소 혼잡하지만 주차 규격선이 뚜렷하고 동선이 잘 정리되어 있습니다.",
        "tags": [
            "오피스 밀집",
            "표준 규격선",
            "수월한 출입"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.179762,
            "lng": 128.553198,
            "title": "경남대 미술관 주차장 인근 지하차도 진출입로 병목 구간",
            "desc": "지하차도에서 지상으로 고속 합류하는 차량들의 돌출이 잦으니 비상등 점멸 대기하십시오."
        }
    },
    {
        "id": 80,
        "prkplceNo": "PK-CHANGWON-020",
        "prkplceNm": "경남대 제2공학관 주차장",
        "latitude": 35.1782,
        "longitude": 128.5525,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "하",
        "price_per_hour": 1000,
        "description": "한적하고 조용한 공원 옆 야외 주차장으로 주말 산책객 방문 시간대를 제외하면 상시 여유롭고 안전한 주차가 가능합니다.",
        "tags": [
            "공원 주차장",
            "지상 노외",
            "초보 추천"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.178594,
            "lng": 128.552429,
            "title": "경남대 제2공학관 주차장 인근 화물 탑차 조업 및 하역 정차",
            "desc": "택배 차량 및 화물차가 주차장 램프 출구를 침범 정차하므로 넓은 사각지대를 조심하세요."
        }
    },
    {
        "id": 81,
        "prkplceNo": "PK-CHANGWON-021",
        "prkplceNm": "마산역 제1공영주차장",
        "latitude": 35.2212,
        "longitude": 128.5818,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "하",
        "price_per_hour": 1000,
        "description": "넓고 쾌적한 지상 주차 공간으로 입출차 통로폭이 넓고 장애물이 없어 초보 운전자분들이 가장 편하게 이용할 수 있습니다.",
        "tags": [
            "초보 추천",
            "지상 평지",
            "진입 수월"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.2216,
            "lng": 128.5818,
            "title": "마산역 제1공영주차장 인근 스쿨존 어린이 통행로",
            "desc": "등하교 시간 초등학생 통행량이 급증하므로 시속 20km 이하로 감속 운행하십시오."
        }
    },
    {
        "id": 82,
        "prkplceNo": "PK-CHANGWON-022",
        "prkplceNm": "마산역 제2공영주차장",
        "latitude": 35.222141,
        "longitude": 128.581602,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "중",
        "price_per_hour": 1200,
        "description": "오피스 상업 밀집지역 빌딩 지하 주차장으로 주차 구획은 표준 규격이나 기둥 사각지대가 존재하므로 서행하십시오.",
        "tags": [
            "지하 주차",
            "기둥 인근 서행",
            "주중 혼잡"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.222452,
            "lng": 128.581853,
            "title": "마산역 제2공영주차장 인근 이면도로 불법 주정차 구역",
            "desc": "이면도로 양측에 불법 주정차가 심하여 양방향 교행이 불가능하니 양보 운전하십시오."
        }
    },
    {
        "id": 83,
        "prkplceNo": "PK-CHANGWON-023",
        "prkplceNm": "마산역 동측 노외주차장",
        "latitude": 35.222861,
        "longitude": 128.580625,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "상",
        "price_per_hour": 1500,
        "description": "진출입로 회전 구간과 램프폭이 다소 협소한 주차 빌딩입니다. 입출차 시 휠 긁힘과 범퍼 접촉에 특별히 유의해 주시기 바랍니다.",
        "tags": [
            "램프 협소",
            "급커브 주의",
            "출퇴근 혼잡"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.222946,
            "lng": 128.581016,
            "title": "마산역 동측 노외주차장 인근 사거리 꼬리물기 상습 구간",
            "desc": "신호 변경 시 꼬리물기 차량 및 무리한 진입 차량이 잦아 추돌 우려가 큽니다."
        }
    },
    {
        "id": 84,
        "prkplceNo": "PK-CHANGWON-024",
        "prkplceNm": "마산역 서측 지하주차장",
        "latitude": 35.222899,
        "longitude": 128.579215,
        "prkcmprt": 120,
        "curParkCnt": 84,
        "difficulty": "하",
        "price_per_hour": 2000,
        "description": "도로변에 평행으로 주차하는 노상 구역입니다. 주행 중인 뒤쪽 차량들의 흐름을 보며 안전하게 진입을 시도하셔야 합니다.",
        "tags": [
            "평행 주차",
            "도로변 노상",
            "대기 정체"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.22272,
            "lng": 128.579573,
            "title": "마산역 서측 지하주차장 인근 배달 이륜차 돌발 출몰 지역",
            "desc": "골목 코너 사각지대에서 오토바이가 급제동 없이 불쑥 튀어나올 수 있으니 방어운전 요망."
        }
    },
    {
        "id": 85,
        "prkplceNo": "PK-CHANGWON-025",
        "prkplceNm": "마산역 남측 노상주차장",
        "latitude": 35.222072,
        "longitude": 128.578017,
        "prkcmprt": 150,
        "curParkCnt": 112,
        "difficulty": "중",
        "price_per_hour": 1000,
        "description": "최신식 입체 주차타워로 차량용 엘리베이터 진입 시 타이어를 정렬하여 정교하게 조작해야 하며 출구 경사가 높은 편입니다.",
        "tags": [
            "주차타워",
            "넓은 진입로",
            "높은 출구 경사"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.221708,
            "lng": 128.578183,
            "title": "마산역 남측 노상주차장 인근 일방통행 역주행 주의 지점",
            "desc": "착오로 일방통행로에 진입하려는 역주행 차량이 존재할 수 있으니 표지판을 엄수하십시오."
        }
    },
    {
        "id": 86,
        "prkplceNo": "PK-CHANGWON-026",
        "prkplceNm": "마산역 북측 주차타워",
        "latitude": 35.220631,
        "longitude": 128.577681,
        "prkcmprt": 180,
        "curParkCnt": 144,
        "difficulty": "상",
        "price_per_hour": 1200,
        "description": "장애물이나 벽면 충돌 우려가 전혀 없는 넓은 야외 노외주차장으로 전면 및 후진 주차 실습에 최적의 요건을 제공합니다.",
        "tags": [
            "야외 노외",
            "초보 환영",
            "넓은 구획"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.220243,
            "lng": 128.577582,
            "title": "마산역 북측 주차타워 인근 광역 버스 환승 정체 교차로",
            "desc": "대형 노선 버스들의 우회전 궤적이 넓어 주행 차량을 위협할 수 있으니 안전거리를 넓게 확보하십시오."
        }
    },
    {
        "id": 87,
        "prkplceNo": "PK-CHANGWON-027",
        "prkplceNm": "마산역 역전 공영주차장",
        "latitude": 35.219198,
        "longitude": 128.578522,
        "prkcmprt": 200,
        "curParkCnt": 170,
        "difficulty": "하",
        "price_per_hour": 1500,
        "description": "상가 밀집 지역에 위치하여 주말 및 야간에 극도로 혼잡하며, 지하 램프 나선 코너가 좁아 기둥 사각지대에 주의해야 합니다.",
        "tags": [
            "나선형 램프",
            "만차 대기",
            "좁은 기둥"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.218958,
            "lng": 128.578202,
            "title": "마산역 역전 공영주차장 인근 택시 승강구역 차선 엉킴 지점",
            "desc": "픽업 및 대기 택시들이 하위 차선을 점유하여 급차선 변경 차량이 다수 발생합니다."
        }
    },
    {
        "id": 88,
        "prkplceNo": "PK-CHANGWON-028",
        "prkplceNm": "마산역 중앙 주차타워",
        "latitude": 35.218502,
        "longitude": 128.580307,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "중",
        "price_per_hour": 2000,
        "description": "지상 단층 평면 주차장으로 앞뒤 주차 폭에 충분한 여유 공간이 있어 초보자가 대형 SUV나 승용차를 대기 수월합니다.",
        "tags": [
            "지상 노외",
            "초보 적극추천",
            "장애물 없음"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.218516,
            "lng": 128.579907,
            "title": "마산역 중앙 주차타워 인근 전통시장 입구 보행자 무단횡단",
            "desc": "유모차 및 고령의 보행자분들이 수시로 도로를 건너므로 시야 확보 및 상시 정지 준비 필수."
        }
    },
    {
        "id": 89,
        "prkplceNo": "PK-CHANGWON-029",
        "prkplceNm": "마산역 야외 임시주차장",
        "latitude": 35.219009,
        "longitude": 128.582296,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "상",
        "price_per_hour": 1000,
        "description": "비즈니스 오피스 연계 주차장으로 주중 출퇴근 시간대에 다소 혼잡하지만 주차 규격선이 뚜렷하고 동선이 잘 정리되어 있습니다.",
        "tags": [
            "오피스 밀집",
            "표준 규격선",
            "수월한 출입"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.219271,
            "lng": 128.581994,
            "title": "마산역 야외 임시주차장 인근 지하차도 진출입로 병목 구간",
            "desc": "지하차도에서 지상으로 고속 합류하는 차량들의 돌출이 잦으니 비상등 점멸 대기하십시오."
        }
    },
    {
        "id": 90,
        "prkplceNo": "PK-CHANGWON-030",
        "prkplceNm": "마산역 골목 노상주차장",
        "latitude": 35.22065,
        "longitude": 128.583546,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "하",
        "price_per_hour": 1200,
        "description": "한적하고 조용한 공원 옆 야외 주차장으로 주말 산책객 방문 시간대를 제외하면 상시 여유롭고 안전한 주차가 가능합니다.",
        "tags": [
            "공원 주차장",
            "지상 노외",
            "초보 추천"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.221044,
            "lng": 128.583475,
            "title": "마산역 골목 노상주차장 인근 화물 탑차 조업 및 하역 정차",
            "desc": "택배 차량 및 화물차가 주차장 램프 출구를 침범 정차하므로 넓은 사각지대를 조심하세요."
        }
    },
    {
        "id": 91,
        "prkplceNo": "PK-CHANGWON-031",
        "prkplceNm": "창원중앙역 제1공영주차장",
        "latitude": 35.2358,
        "longitude": 128.7346,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "하",
        "price_per_hour": 1000,
        "description": "넓고 쾌적한 지상 주차 공간으로 입출차 통로폭이 넓고 장애물이 없어 초보 운전자분들이 가장 편하게 이용할 수 있습니다.",
        "tags": [
            "초보 추천",
            "지상 평지",
            "진입 수월"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.2362,
            "lng": 128.7346,
            "title": "창원중앙역 제1공영주차장 인근 스쿨존 어린이 통행로",
            "desc": "등하교 시간 초등학생 통행량이 급증하므로 시속 20km 이하로 감속 운행하십시오."
        }
    },
    {
        "id": 92,
        "prkplceNo": "PK-CHANGWON-032",
        "prkplceNm": "창원중앙역 제2공영주차장",
        "latitude": 35.236741,
        "longitude": 128.734402,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "중",
        "price_per_hour": 1200,
        "description": "오피스 상업 밀집지역 빌딩 지하 주차장으로 주차 구획은 표준 규격이나 기둥 사각지대가 존재하므로 서행하십시오.",
        "tags": [
            "지하 주차",
            "기둥 인근 서행",
            "주중 혼잡"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.237052,
            "lng": 128.734653,
            "title": "창원중앙역 제2공영주차장 인근 이면도로 불법 주정차 구역",
            "desc": "이면도로 양측에 불법 주정차가 심하여 양방향 교행이 불가능하니 양보 운전하십시오."
        }
    },
    {
        "id": 93,
        "prkplceNo": "PK-CHANGWON-033",
        "prkplceNm": "창원중앙역 동측 노외주차장",
        "latitude": 35.237461,
        "longitude": 128.733425,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "상",
        "price_per_hour": 1500,
        "description": "진출입로 회전 구간과 램프폭이 다소 협소한 주차 빌딩입니다. 입출차 시 휠 긁힘과 범퍼 접촉에 특별히 유의해 주시기 바랍니다.",
        "tags": [
            "램프 협소",
            "급커브 주의",
            "출퇴근 혼잡"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.237546,
            "lng": 128.733816,
            "title": "창원중앙역 동측 노외주차장 인근 사거리 꼬리물기 상습 구간",
            "desc": "신호 변경 시 꼬리물기 차량 및 무리한 진입 차량이 잦아 추돌 우려가 큽니다."
        }
    },
    {
        "id": 94,
        "prkplceNo": "PK-CHANGWON-034",
        "prkplceNm": "창원중앙역 서측 지하주차장",
        "latitude": 35.237499,
        "longitude": 128.732015,
        "prkcmprt": 120,
        "curParkCnt": 84,
        "difficulty": "하",
        "price_per_hour": 2000,
        "description": "도로변에 평행으로 주차하는 노상 구역입니다. 주행 중인 뒤쪽 차량들의 흐름을 보며 안전하게 진입을 시도하셔야 합니다.",
        "tags": [
            "평행 주차",
            "도로변 노상",
            "대기 정체"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.23732,
            "lng": 128.732373,
            "title": "창원중앙역 서측 지하주차장 인근 배달 이륜차 돌발 출몰 지역",
            "desc": "골목 코너 사각지대에서 오토바이가 급제동 없이 불쑥 튀어나올 수 있으니 방어운전 요망."
        }
    },
    {
        "id": 95,
        "prkplceNo": "PK-CHANGWON-035",
        "prkplceNm": "창원중앙역 남측 노상주차장",
        "latitude": 35.236672,
        "longitude": 128.730817,
        "prkcmprt": 150,
        "curParkCnt": 112,
        "difficulty": "중",
        "price_per_hour": 1000,
        "description": "최신식 입체 주차타워로 차량용 엘리베이터 진입 시 타이어를 정렬하여 정교하게 조작해야 하며 출구 경사가 높은 편입니다.",
        "tags": [
            "주차타워",
            "넓은 진입로",
            "높은 출구 경사"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.236308,
            "lng": 128.730983,
            "title": "창원중앙역 남측 노상주차장 인근 일방통행 역주행 주의 지점",
            "desc": "착오로 일방통행로에 진입하려는 역주행 차량이 존재할 수 있으니 표지판을 엄수하십시오."
        }
    },
    {
        "id": 96,
        "prkplceNo": "PK-CHANGWON-036",
        "prkplceNm": "창원중앙역 북측 주차타워",
        "latitude": 35.235231,
        "longitude": 128.730481,
        "prkcmprt": 180,
        "curParkCnt": 144,
        "difficulty": "상",
        "price_per_hour": 1200,
        "description": "장애물이나 벽면 충돌 우려가 전혀 없는 넓은 야외 노외주차장으로 전면 및 후진 주차 실습에 최적의 요건을 제공합니다.",
        "tags": [
            "야외 노외",
            "초보 환영",
            "넓은 구획"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.234843,
            "lng": 128.730382,
            "title": "창원중앙역 북측 주차타워 인근 광역 버스 환승 정체 교차로",
            "desc": "대형 노선 버스들의 우회전 궤적이 넓어 주행 차량을 위협할 수 있으니 안전거리를 넓게 확보하십시오."
        }
    },
    {
        "id": 97,
        "prkplceNo": "PK-CHANGWON-037",
        "prkplceNm": "창원중앙역 역전 공영주차장",
        "latitude": 35.233798,
        "longitude": 128.731322,
        "prkcmprt": 200,
        "curParkCnt": 170,
        "difficulty": "하",
        "price_per_hour": 1500,
        "description": "상가 밀집 지역에 위치하여 주말 및 야간에 극도로 혼잡하며, 지하 램프 나선 코너가 좁아 기둥 사각지대에 주의해야 합니다.",
        "tags": [
            "나선형 램프",
            "만차 대기",
            "좁은 기둥"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.233558,
            "lng": 128.731002,
            "title": "창원중앙역 역전 공영주차장 인근 택시 승강구역 차선 엉킴 지점",
            "desc": "픽업 및 대기 택시들이 하위 차선을 점유하여 급차선 변경 차량이 다수 발생합니다."
        }
    },
    {
        "id": 98,
        "prkplceNo": "PK-CHANGWON-038",
        "prkplceNm": "창원중앙역 중앙 주차타워",
        "latitude": 35.233102,
        "longitude": 128.733107,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "중",
        "price_per_hour": 2000,
        "description": "지상 단층 평면 주차장으로 앞뒤 주차 폭에 충분한 여유 공간이 있어 초보자가 대형 SUV나 승용차를 대기 수월합니다.",
        "tags": [
            "지상 노외",
            "초보 적극추천",
            "장애물 없음"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.233116,
            "lng": 128.732707,
            "title": "창원중앙역 중앙 주차타워 인근 전통시장 입구 보행자 무단횡단",
            "desc": "유모차 및 고령의 보행자분들이 수시로 도로를 건너므로 시야 확보 및 상시 정지 준비 필수."
        }
    },
    {
        "id": 99,
        "prkplceNo": "PK-CHANGWON-039",
        "prkplceNm": "창원중앙역 야외 임시주차장",
        "latitude": 35.233609,
        "longitude": 128.735096,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "상",
        "price_per_hour": 1000,
        "description": "비즈니스 오피스 연계 주차장으로 주중 출퇴근 시간대에 다소 혼잡하지만 주차 규격선이 뚜렷하고 동선이 잘 정리되어 있습니다.",
        "tags": [
            "오피스 밀집",
            "표준 규격선",
            "수월한 출입"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.233871,
            "lng": 128.734794,
            "title": "창원중앙역 야외 임시주차장 인근 지하차도 진출입로 병목 구간",
            "desc": "지하차도에서 지상으로 고속 합류하는 차량들의 돌출이 잦으니 비상등 점멸 대기하십시오."
        }
    },
    {
        "id": 100,
        "prkplceNo": "PK-CHANGWON-040",
        "prkplceNm": "창원중앙역 골목 노상주차장",
        "latitude": 35.23525,
        "longitude": 128.736346,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "하",
        "price_per_hour": 1200,
        "description": "한적하고 조용한 공원 옆 야외 주차장으로 주말 산책객 방문 시간대를 제외하면 상시 여유롭고 안전한 주차가 가능합니다.",
        "tags": [
            "공원 주차장",
            "지상 노외",
            "초보 추천"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.235644,
            "lng": 128.736275,
            "title": "창원중앙역 골목 노상주차장 인근 화물 탑차 조업 및 하역 정차",
            "desc": "택배 차량 및 화물차가 주차장 램프 출구를 침범 정차하므로 넓은 사각지대를 조심하세요."
        }
    },
    {
        "id": 101,
        "prkplceNo": "PK-CHANGWON-041",
        "prkplceNm": "상남동 제1공영주차장",
        "latitude": 35.2225,
        "longitude": 128.6888,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "하",
        "price_per_hour": 1000,
        "description": "넓고 쾌적한 지상 주차 공간으로 입출차 통로폭이 넓고 장애물이 없어 초보 운전자분들이 가장 편하게 이용할 수 있습니다.",
        "tags": [
            "초보 추천",
            "지상 평지",
            "진입 수월"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.2229,
            "lng": 128.6888,
            "title": "상남동 제1공영주차장 인근 스쿨존 어린이 통행로",
            "desc": "등하교 시간 초등학생 통행량이 급증하므로 시속 20km 이하로 감속 운행하십시오."
        }
    },
    {
        "id": 102,
        "prkplceNo": "PK-CHANGWON-042",
        "prkplceNm": "상남동 제2공영주차장",
        "latitude": 35.223441,
        "longitude": 128.688602,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "중",
        "price_per_hour": 1200,
        "description": "오피스 상업 밀집지역 빌딩 지하 주차장으로 주차 구획은 표준 규격이나 기둥 사각지대가 존재하므로 서행하십시오.",
        "tags": [
            "지하 주차",
            "기둥 인근 서행",
            "주중 혼잡"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.223752,
            "lng": 128.688853,
            "title": "상남동 제2공영주차장 인근 이면도로 불법 주정차 구역",
            "desc": "이면도로 양측에 불법 주정차가 심하여 양방향 교행이 불가능하니 양보 운전하십시오."
        }
    },
    {
        "id": 103,
        "prkplceNo": "PK-CHANGWON-043",
        "prkplceNm": "상남동 동측 노외주차장",
        "latitude": 35.224161,
        "longitude": 128.687625,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "상",
        "price_per_hour": 1500,
        "description": "진출입로 회전 구간과 램프폭이 다소 협소한 주차 빌딩입니다. 입출차 시 휠 긁힘과 범퍼 접촉에 특별히 유의해 주시기 바랍니다.",
        "tags": [
            "램프 협소",
            "급커브 주의",
            "출퇴근 혼잡"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.224246,
            "lng": 128.688016,
            "title": "상남동 동측 노외주차장 인근 사거리 꼬리물기 상습 구간",
            "desc": "신호 변경 시 꼬리물기 차량 및 무리한 진입 차량이 잦아 추돌 우려가 큽니다."
        }
    },
    {
        "id": 104,
        "prkplceNo": "PK-CHANGWON-044",
        "prkplceNm": "상남동 서측 지하주차장",
        "latitude": 35.224199,
        "longitude": 128.686215,
        "prkcmprt": 120,
        "curParkCnt": 84,
        "difficulty": "하",
        "price_per_hour": 2000,
        "description": "도로변에 평행으로 주차하는 노상 구역입니다. 주행 중인 뒤쪽 차량들의 흐름을 보며 안전하게 진입을 시도하셔야 합니다.",
        "tags": [
            "평행 주차",
            "도로변 노상",
            "대기 정체"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.22402,
            "lng": 128.686573,
            "title": "상남동 서측 지하주차장 인근 배달 이륜차 돌발 출몰 지역",
            "desc": "골목 코너 사각지대에서 오토바이가 급제동 없이 불쑥 튀어나올 수 있으니 방어운전 요망."
        }
    },
    {
        "id": 105,
        "prkplceNo": "PK-CHANGWON-045",
        "prkplceNm": "상남동 남측 노상주차장",
        "latitude": 35.223372,
        "longitude": 128.685017,
        "prkcmprt": 150,
        "curParkCnt": 112,
        "difficulty": "중",
        "price_per_hour": 1000,
        "description": "최신식 입체 주차타워로 차량용 엘리베이터 진입 시 타이어를 정렬하여 정교하게 조작해야 하며 출구 경사가 높은 편입니다.",
        "tags": [
            "주차타워",
            "넓은 진입로",
            "높은 출구 경사"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.223008,
            "lng": 128.685183,
            "title": "상남동 남측 노상주차장 인근 일방통행 역주행 주의 지점",
            "desc": "착오로 일방통행로에 진입하려는 역주행 차량이 존재할 수 있으니 표지판을 엄수하십시오."
        }
    },
    {
        "id": 106,
        "prkplceNo": "PK-CHANGWON-046",
        "prkplceNm": "상남동 북측 주차타워",
        "latitude": 35.221931,
        "longitude": 128.684681,
        "prkcmprt": 180,
        "curParkCnt": 144,
        "difficulty": "상",
        "price_per_hour": 1200,
        "description": "장애물이나 벽면 충돌 우려가 전혀 없는 넓은 야외 노외주차장으로 전면 및 후진 주차 실습에 최적의 요건을 제공합니다.",
        "tags": [
            "야외 노외",
            "초보 환영",
            "넓은 구획"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.221543,
            "lng": 128.684582,
            "title": "상남동 북측 주차타워 인근 광역 버스 환승 정체 교차로",
            "desc": "대형 노선 버스들의 우회전 궤적이 넓어 주행 차량을 위협할 수 있으니 안전거리를 넓게 확보하십시오."
        }
    },
    {
        "id": 107,
        "prkplceNo": "PK-CHANGWON-047",
        "prkplceNm": "상남동 역전 공영주차장",
        "latitude": 35.220498,
        "longitude": 128.685522,
        "prkcmprt": 200,
        "curParkCnt": 170,
        "difficulty": "하",
        "price_per_hour": 1500,
        "description": "상가 밀집 지역에 위치하여 주말 및 야간에 극도로 혼잡하며, 지하 램프 나선 코너가 좁아 기둥 사각지대에 주의해야 합니다.",
        "tags": [
            "나선형 램프",
            "만차 대기",
            "좁은 기둥"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.220258,
            "lng": 128.685202,
            "title": "상남동 역전 공영주차장 인근 택시 승강구역 차선 엉킴 지점",
            "desc": "픽업 및 대기 택시들이 하위 차선을 점유하여 급차선 변경 차량이 다수 발생합니다."
        }
    },
    {
        "id": 108,
        "prkplceNo": "PK-CHANGWON-048",
        "prkplceNm": "상남동 중앙 주차타워",
        "latitude": 35.219802,
        "longitude": 128.687307,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "중",
        "price_per_hour": 2000,
        "description": "지상 단층 평면 주차장으로 앞뒤 주차 폭에 충분한 여유 공간이 있어 초보자가 대형 SUV나 승용차를 대기 수월합니다.",
        "tags": [
            "지상 노외",
            "초보 적극추천",
            "장애물 없음"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.219816,
            "lng": 128.686907,
            "title": "상남동 중앙 주차타워 인근 전통시장 입구 보행자 무단횡단",
            "desc": "유모차 및 고령의 보행자분들이 수시로 도로를 건너므로 시야 확보 및 상시 정지 준비 필수."
        }
    },
    {
        "id": 109,
        "prkplceNo": "PK-CHANGWON-049",
        "prkplceNm": "상남동 야외 임시주차장",
        "latitude": 35.220309,
        "longitude": 128.689296,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "상",
        "price_per_hour": 1000,
        "description": "비즈니스 오피스 연계 주차장으로 주중 출퇴근 시간대에 다소 혼잡하지만 주차 규격선이 뚜렷하고 동선이 잘 정리되어 있습니다.",
        "tags": [
            "오피스 밀집",
            "표준 규격선",
            "수월한 출입"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.220571,
            "lng": 128.688994,
            "title": "상남동 야외 임시주차장 인근 지하차도 진출입로 병목 구간",
            "desc": "지하차도에서 지상으로 고속 합류하는 차량들의 돌출이 잦으니 비상등 점멸 대기하십시오."
        }
    },
    {
        "id": 110,
        "prkplceNo": "PK-CHANGWON-050",
        "prkplceNm": "상남동 골목 노상주차장",
        "latitude": 35.22195,
        "longitude": 128.690546,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "하",
        "price_per_hour": 1200,
        "description": "한적하고 조용한 공원 옆 야외 주차장으로 주말 산책객 방문 시간대를 제외하면 상시 여유롭고 안전한 주차가 가능합니다.",
        "tags": [
            "공원 주차장",
            "지상 노외",
            "초보 추천"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.222344,
            "lng": 128.690475,
            "title": "상남동 골목 노상주차장 인근 화물 탑차 조업 및 하역 정차",
            "desc": "택배 차량 및 화물차가 주차장 램프 출구를 침범 정차하므로 넓은 사각지대를 조심하세요."
        }
    },
    {
        "id": 111,
        "prkplceNo": "PK-CHANGWON-051",
        "prkplceNm": "창원시청 제1공영주차장",
        "latitude": 35.2285,
        "longitude": 128.6827,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "하",
        "price_per_hour": 1000,
        "description": "넓고 쾌적한 지상 주차 공간으로 입출차 통로폭이 넓고 장애물이 없어 초보 운전자분들이 가장 편하게 이용할 수 있습니다.",
        "tags": [
            "초보 추천",
            "지상 평지",
            "진입 수월"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.2289,
            "lng": 128.6827,
            "title": "창원시청 제1공영주차장 인근 스쿨존 어린이 통행로",
            "desc": "등하교 시간 초등학생 통행량이 급증하므로 시속 20km 이하로 감속 운행하십시오."
        }
    },
    {
        "id": 112,
        "prkplceNo": "PK-CHANGWON-052",
        "prkplceNm": "창원시청 제2공영주차장",
        "latitude": 35.229441,
        "longitude": 128.682502,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "중",
        "price_per_hour": 1200,
        "description": "오피스 상업 밀집지역 빌딩 지하 주차장으로 주차 구획은 표준 규격이나 기둥 사각지대가 존재하므로 서행하십시오.",
        "tags": [
            "지하 주차",
            "기둥 인근 서행",
            "주중 혼잡"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.229752,
            "lng": 128.682753,
            "title": "창원시청 제2공영주차장 인근 이면도로 불법 주정차 구역",
            "desc": "이면도로 양측에 불법 주정차가 심하여 양방향 교행이 불가능하니 양보 운전하십시오."
        }
    },
    {
        "id": 113,
        "prkplceNo": "PK-CHANGWON-053",
        "prkplceNm": "창원시청 동측 노외주차장",
        "latitude": 35.230161,
        "longitude": 128.681525,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "상",
        "price_per_hour": 1500,
        "description": "진출입로 회전 구간과 램프폭이 다소 협소한 주차 빌딩입니다. 입출차 시 휠 긁힘과 범퍼 접촉에 특별히 유의해 주시기 바랍니다.",
        "tags": [
            "램프 협소",
            "급커브 주의",
            "출퇴근 혼잡"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.230246,
            "lng": 128.681916,
            "title": "창원시청 동측 노외주차장 인근 사거리 꼬리물기 상습 구간",
            "desc": "신호 변경 시 꼬리물기 차량 및 무리한 진입 차량이 잦아 추돌 우려가 큽니다."
        }
    },
    {
        "id": 114,
        "prkplceNo": "PK-CHANGWON-054",
        "prkplceNm": "창원시청 서측 지하주차장",
        "latitude": 35.230199,
        "longitude": 128.680115,
        "prkcmprt": 120,
        "curParkCnt": 84,
        "difficulty": "하",
        "price_per_hour": 2000,
        "description": "도로변에 평행으로 주차하는 노상 구역입니다. 주행 중인 뒤쪽 차량들의 흐름을 보며 안전하게 진입을 시도하셔야 합니다.",
        "tags": [
            "평행 주차",
            "도로변 노상",
            "대기 정체"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.23002,
            "lng": 128.680473,
            "title": "창원시청 서측 지하주차장 인근 배달 이륜차 돌발 출몰 지역",
            "desc": "골목 코너 사각지대에서 오토바이가 급제동 없이 불쑥 튀어나올 수 있으니 방어운전 요망."
        }
    },
    {
        "id": 115,
        "prkplceNo": "PK-CHANGWON-055",
        "prkplceNm": "창원시청 남측 노상주차장",
        "latitude": 35.229372,
        "longitude": 128.678917,
        "prkcmprt": 150,
        "curParkCnt": 112,
        "difficulty": "중",
        "price_per_hour": 1000,
        "description": "최신식 입체 주차타워로 차량용 엘리베이터 진입 시 타이어를 정렬하여 정교하게 조작해야 하며 출구 경사가 높은 편입니다.",
        "tags": [
            "주차타워",
            "넓은 진입로",
            "높은 출구 경사"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.229008,
            "lng": 128.679083,
            "title": "창원시청 남측 노상주차장 인근 일방통행 역주행 주의 지점",
            "desc": "착오로 일방통행로에 진입하려는 역주행 차량이 존재할 수 있으니 표지판을 엄수하십시오."
        }
    },
    {
        "id": 116,
        "prkplceNo": "PK-CHANGWON-056",
        "prkplceNm": "창원시청 북측 주차타워",
        "latitude": 35.227931,
        "longitude": 128.678581,
        "prkcmprt": 180,
        "curParkCnt": 144,
        "difficulty": "상",
        "price_per_hour": 1200,
        "description": "장애물이나 벽면 충돌 우려가 전혀 없는 넓은 야외 노외주차장으로 전면 및 후진 주차 실습에 최적의 요건을 제공합니다.",
        "tags": [
            "야외 노외",
            "초보 환영",
            "넓은 구획"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.227543,
            "lng": 128.678482,
            "title": "창원시청 북측 주차타워 인근 광역 버스 환승 정체 교차로",
            "desc": "대형 노선 버스들의 우회전 궤적이 넓어 주행 차량을 위협할 수 있으니 안전거리를 넓게 확보하십시오."
        }
    },
    {
        "id": 117,
        "prkplceNo": "PK-CHANGWON-057",
        "prkplceNm": "창원시청 역전 공영주차장",
        "latitude": 35.226498,
        "longitude": 128.679422,
        "prkcmprt": 200,
        "curParkCnt": 170,
        "difficulty": "하",
        "price_per_hour": 1500,
        "description": "상가 밀집 지역에 위치하여 주말 및 야간에 극도로 혼잡하며, 지하 램프 나선 코너가 좁아 기둥 사각지대에 주의해야 합니다.",
        "tags": [
            "나선형 램프",
            "만차 대기",
            "좁은 기둥"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.226258,
            "lng": 128.679102,
            "title": "창원시청 역전 공영주차장 인근 택시 승강구역 차선 엉킴 지점",
            "desc": "픽업 및 대기 택시들이 하위 차선을 점유하여 급차선 변경 차량이 다수 발생합니다."
        }
    },
    {
        "id": 118,
        "prkplceNo": "PK-CHANGWON-058",
        "prkplceNm": "창원시청 중앙 주차타워",
        "latitude": 35.225802,
        "longitude": 128.681207,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "중",
        "price_per_hour": 2000,
        "description": "지상 단층 평면 주차장으로 앞뒤 주차 폭에 충분한 여유 공간이 있어 초보자가 대형 SUV나 승용차를 대기 수월합니다.",
        "tags": [
            "지상 노외",
            "초보 적극추천",
            "장애물 없음"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.225816,
            "lng": 128.680807,
            "title": "창원시청 중앙 주차타워 인근 전통시장 입구 보행자 무단횡단",
            "desc": "유모차 및 고령의 보행자분들이 수시로 도로를 건너므로 시야 확보 및 상시 정지 준비 필수."
        }
    },
    {
        "id": 119,
        "prkplceNo": "PK-CHANGWON-059",
        "prkplceNm": "창원시청 야외 임시주차장",
        "latitude": 35.226309,
        "longitude": 128.683196,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "상",
        "price_per_hour": 1000,
        "description": "비즈니스 오피스 연계 주차장으로 주중 출퇴근 시간대에 다소 혼잡하지만 주차 규격선이 뚜렷하고 동선이 잘 정리되어 있습니다.",
        "tags": [
            "오피스 밀집",
            "표준 규격선",
            "수월한 출입"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.226571,
            "lng": 128.682894,
            "title": "창원시청 야외 임시주차장 인근 지하차도 진출입로 병목 구간",
            "desc": "지하차도에서 지상으로 고속 합류하는 차량들의 돌출이 잦으니 비상등 점멸 대기하십시오."
        }
    },
    {
        "id": 120,
        "prkplceNo": "PK-CHANGWON-060",
        "prkplceNm": "창원시청 골목 노상주차장",
        "latitude": 35.22795,
        "longitude": 128.684446,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "하",
        "price_per_hour": 1200,
        "description": "한적하고 조용한 공원 옆 야외 주차장으로 주말 산책객 방문 시간대를 제외하면 상시 여유롭고 안전한 주차가 가능합니다.",
        "tags": [
            "공원 주차장",
            "지상 노외",
            "초보 추천"
        ],
        "region": "창원",
        "dangerZone": {
            "lat": 35.228344,
            "lng": 128.684375,
            "title": "창원시청 골목 노상주차장 인근 화물 탑차 조업 및 하역 정차",
            "desc": "택배 차량 및 화물차가 주차장 램프 출구를 침범 정차하므로 넓은 사각지대를 조심하세요."
        }
    },
    {
        "id": 121,
        "prkplceNo": "PK-BUSAN-001",
        "prkplceNm": "서면역 제1공영주차장",
        "latitude": 35.1587,
        "longitude": 129.0617,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "하",
        "price_per_hour": 1500,
        "description": "넓고 쾌적한 지상 주차 공간으로 입출차 통로폭이 넓고 장애물이 없어 초보 운전자분들이 가장 편하게 이용할 수 있습니다.",
        "tags": [
            "초보 추천",
            "지상 평지",
            "진입 수월"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.1591,
            "lng": 129.0617,
            "title": "서면역 제1공영주차장 인근 스쿨존 어린이 통행로",
            "desc": "등하교 시간 초등학생 통행량이 급증하므로 시속 20km 이하로 감속 운행하십시오."
        }
    },
    {
        "id": 122,
        "prkplceNo": "PK-BUSAN-002",
        "prkplceNm": "서면역 제2공영주차장",
        "latitude": 35.159641,
        "longitude": 129.061502,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "중",
        "price_per_hour": 2000,
        "description": "오피스 상업 밀집지역 빌딩 지하 주차장으로 주차 구획은 표준 규격이나 기둥 사각지대가 존재하므로 서행하십시오.",
        "tags": [
            "지하 주차",
            "기둥 인근 서행",
            "주중 혼잡"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.159952,
            "lng": 129.061753,
            "title": "서면역 제2공영주차장 인근 이면도로 불법 주정차 구역",
            "desc": "이면도로 양측에 불법 주정차가 심하여 양방향 교행이 불가능하니 양보 운전하십시오."
        }
    },
    {
        "id": 123,
        "prkplceNo": "PK-BUSAN-003",
        "prkplceNm": "서면역 동측 노외주차장",
        "latitude": 35.160361,
        "longitude": 129.060525,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "상",
        "price_per_hour": 2400,
        "description": "진출입로 회전 구간과 램프폭이 다소 협소한 주차 빌딩입니다. 입출차 시 휠 긁힘과 범퍼 접촉에 특별히 유의해 주시기 바랍니다.",
        "tags": [
            "램프 협소",
            "급커브 주의",
            "출퇴근 혼잡"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.160446,
            "lng": 129.060916,
            "title": "서면역 동측 노외주차장 인근 사거리 꼬리물기 상습 구간",
            "desc": "신호 변경 시 꼬리물기 차량 및 무리한 진입 차량이 잦아 추돌 우려가 큽니다."
        }
    },
    {
        "id": 124,
        "prkplceNo": "PK-BUSAN-004",
        "prkplceNm": "서면역 서측 지하주차장",
        "latitude": 35.160399,
        "longitude": 129.059115,
        "prkcmprt": 120,
        "curParkCnt": 84,
        "difficulty": "하",
        "price_per_hour": 2500,
        "description": "도로변에 평행으로 주차하는 노상 구역입니다. 주행 중인 뒤쪽 차량들의 흐름을 보며 안전하게 진입을 시도하셔야 합니다.",
        "tags": [
            "평행 주차",
            "도로변 노상",
            "대기 정체"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.16022,
            "lng": 129.059473,
            "title": "서면역 서측 지하주차장 인근 배달 이륜차 돌발 출몰 지역",
            "desc": "골목 코너 사각지대에서 오토바이가 급제동 없이 불쑥 튀어나올 수 있으니 방어운전 요망."
        }
    },
    {
        "id": 125,
        "prkplceNo": "PK-BUSAN-005",
        "prkplceNm": "서면역 남측 노상주차장",
        "latitude": 35.159572,
        "longitude": 129.057917,
        "prkcmprt": 150,
        "curParkCnt": 112,
        "difficulty": "중",
        "price_per_hour": 1500,
        "description": "최신식 입체 주차타워로 차량용 엘리베이터 진입 시 타이어를 정렬하여 정교하게 조작해야 하며 출구 경사가 높은 편입니다.",
        "tags": [
            "주차타워",
            "넓은 진입로",
            "높은 출구 경사"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.159208,
            "lng": 129.058083,
            "title": "서면역 남측 노상주차장 인근 일방통행 역주행 주의 지점",
            "desc": "착오로 일방통행로에 진입하려는 역주행 차량이 존재할 수 있으니 표지판을 엄수하십시오."
        }
    },
    {
        "id": 126,
        "prkplceNo": "PK-BUSAN-006",
        "prkplceNm": "서면역 북측 주차타워",
        "latitude": 35.158131,
        "longitude": 129.057581,
        "prkcmprt": 180,
        "curParkCnt": 144,
        "difficulty": "상",
        "price_per_hour": 2000,
        "description": "장애물이나 벽면 충돌 우려가 전혀 없는 넓은 야외 노외주차장으로 전면 및 후진 주차 실습에 최적의 요건을 제공합니다.",
        "tags": [
            "야외 노외",
            "초보 환영",
            "넓은 구획"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.157743,
            "lng": 129.057482,
            "title": "서면역 북측 주차타워 인근 광역 버스 환승 정체 교차로",
            "desc": "대형 노선 버스들의 우회전 궤적이 넓어 주행 차량을 위협할 수 있으니 안전거리를 넓게 확보하십시오."
        }
    },
    {
        "id": 127,
        "prkplceNo": "PK-BUSAN-007",
        "prkplceNm": "서면역 역전 공영주차장",
        "latitude": 35.156698,
        "longitude": 129.058422,
        "prkcmprt": 200,
        "curParkCnt": 170,
        "difficulty": "하",
        "price_per_hour": 2400,
        "description": "상가 밀집 지역에 위치하여 주말 및 야간에 극도로 혼잡하며, 지하 램프 나선 코너가 좁아 기둥 사각지대에 주의해야 합니다.",
        "tags": [
            "나선형 램프",
            "만차 대기",
            "좁은 기둥"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.156458,
            "lng": 129.058102,
            "title": "서면역 역전 공영주차장 인근 택시 승강구역 차선 엉킴 지점",
            "desc": "픽업 및 대기 택시들이 하위 차선을 점유하여 급차선 변경 차량이 다수 발생합니다."
        }
    },
    {
        "id": 128,
        "prkplceNo": "PK-BUSAN-008",
        "prkplceNm": "서면역 중앙 주차타워",
        "latitude": 35.156002,
        "longitude": 129.060207,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "중",
        "price_per_hour": 2500,
        "description": "지상 단층 평면 주차장으로 앞뒤 주차 폭에 충분한 여유 공간이 있어 초보자가 대형 SUV나 승용차를 대기 수월합니다.",
        "tags": [
            "지상 노외",
            "초보 적극추천",
            "장애물 없음"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.156016,
            "lng": 129.059807,
            "title": "서면역 중앙 주차타워 인근 전통시장 입구 보행자 무단횡단",
            "desc": "유모차 및 고령의 보행자분들이 수시로 도로를 건너므로 시야 확보 및 상시 정지 준비 필수."
        }
    },
    {
        "id": 129,
        "prkplceNo": "PK-BUSAN-009",
        "prkplceNm": "서면역 야외 임시주차장",
        "latitude": 35.156509,
        "longitude": 129.062196,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "상",
        "price_per_hour": 1500,
        "description": "비즈니스 오피스 연계 주차장으로 주중 출퇴근 시간대에 다소 혼잡하지만 주차 규격선이 뚜렷하고 동선이 잘 정리되어 있습니다.",
        "tags": [
            "오피스 밀집",
            "표준 규격선",
            "수월한 출입"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.156771,
            "lng": 129.061894,
            "title": "서면역 야외 임시주차장 인근 지하차도 진출입로 병목 구간",
            "desc": "지하차도에서 지상으로 고속 합류하는 차량들의 돌출이 잦으니 비상등 점멸 대기하십시오."
        }
    },
    {
        "id": 130,
        "prkplceNo": "PK-BUSAN-010",
        "prkplceNm": "서면역 골목 노상주차장",
        "latitude": 35.15815,
        "longitude": 129.063446,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "하",
        "price_per_hour": 2000,
        "description": "한적하고 조용한 공원 옆 야외 주차장으로 주말 산책객 방문 시간대를 제외하면 상시 여유롭고 안전한 주차가 가능합니다.",
        "tags": [
            "공원 주차장",
            "지상 노외",
            "초보 추천"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.158544,
            "lng": 129.063375,
            "title": "서면역 골목 노상주차장 인근 화물 탑차 조업 및 하역 정차",
            "desc": "택배 차량 및 화물차가 주차장 램프 출구를 침범 정차하므로 넓은 사각지대를 조심하세요."
        }
    },
    {
        "id": 131,
        "prkplceNo": "PK-BUSAN-011",
        "prkplceNm": "부산역 제1공영주차장",
        "latitude": 35.1152,
        "longitude": 129.0438,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "하",
        "price_per_hour": 1500,
        "description": "넓고 쾌적한 지상 주차 공간으로 입출차 통로폭이 넓고 장애물이 없어 초보 운전자분들이 가장 편하게 이용할 수 있습니다.",
        "tags": [
            "초보 추천",
            "지상 평지",
            "진입 수월"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.1156,
            "lng": 129.0438,
            "title": "부산역 제1공영주차장 인근 스쿨존 어린이 통행로",
            "desc": "등하교 시간 초등학생 통행량이 급증하므로 시속 20km 이하로 감속 운행하십시오."
        }
    },
    {
        "id": 132,
        "prkplceNo": "PK-BUSAN-012",
        "prkplceNm": "부산역 제2공영주차장",
        "latitude": 35.116141,
        "longitude": 129.043602,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "중",
        "price_per_hour": 2000,
        "description": "오피스 상업 밀집지역 빌딩 지하 주차장으로 주차 구획은 표준 규격이나 기둥 사각지대가 존재하므로 서행하십시오.",
        "tags": [
            "지하 주차",
            "기둥 인근 서행",
            "주중 혼잡"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.116452,
            "lng": 129.043853,
            "title": "부산역 제2공영주차장 인근 이면도로 불법 주정차 구역",
            "desc": "이면도로 양측에 불법 주정차가 심하여 양방향 교행이 불가능하니 양보 운전하십시오."
        }
    },
    {
        "id": 133,
        "prkplceNo": "PK-BUSAN-013",
        "prkplceNm": "부산역 동측 노외주차장",
        "latitude": 35.116861,
        "longitude": 129.042625,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "상",
        "price_per_hour": 2400,
        "description": "진출입로 회전 구간과 램프폭이 다소 협소한 주차 빌딩입니다. 입출차 시 휠 긁힘과 범퍼 접촉에 특별히 유의해 주시기 바랍니다.",
        "tags": [
            "램프 협소",
            "급커브 주의",
            "출퇴근 혼잡"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.116946,
            "lng": 129.043016,
            "title": "부산역 동측 노외주차장 인근 사거리 꼬리물기 상습 구간",
            "desc": "신호 변경 시 꼬리물기 차량 및 무리한 진입 차량이 잦아 추돌 우려가 큽니다."
        }
    },
    {
        "id": 134,
        "prkplceNo": "PK-BUSAN-014",
        "prkplceNm": "부산역 서측 지하주차장",
        "latitude": 35.116899,
        "longitude": 129.041215,
        "prkcmprt": 120,
        "curParkCnt": 84,
        "difficulty": "하",
        "price_per_hour": 2500,
        "description": "도로변에 평행으로 주차하는 노상 구역입니다. 주행 중인 뒤쪽 차량들의 흐름을 보며 안전하게 진입을 시도하셔야 합니다.",
        "tags": [
            "평행 주차",
            "도로변 노상",
            "대기 정체"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.11672,
            "lng": 129.041573,
            "title": "부산역 서측 지하주차장 인근 배달 이륜차 돌발 출몰 지역",
            "desc": "골목 코너 사각지대에서 오토바이가 급제동 없이 불쑥 튀어나올 수 있으니 방어운전 요망."
        }
    },
    {
        "id": 135,
        "prkplceNo": "PK-BUSAN-015",
        "prkplceNm": "부산역 남측 노상주차장",
        "latitude": 35.116072,
        "longitude": 129.040017,
        "prkcmprt": 150,
        "curParkCnt": 112,
        "difficulty": "중",
        "price_per_hour": 1500,
        "description": "최신식 입체 주차타워로 차량용 엘리베이터 진입 시 타이어를 정렬하여 정교하게 조작해야 하며 출구 경사가 높은 편입니다.",
        "tags": [
            "주차타워",
            "넓은 진입로",
            "높은 출구 경사"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.115708,
            "lng": 129.040183,
            "title": "부산역 남측 노상주차장 인근 일방통행 역주행 주의 지점",
            "desc": "착오로 일방통행로에 진입하려는 역주행 차량이 존재할 수 있으니 표지판을 엄수하십시오."
        }
    },
    {
        "id": 136,
        "prkplceNo": "PK-BUSAN-016",
        "prkplceNm": "부산역 북측 주차타워",
        "latitude": 35.114631,
        "longitude": 129.039681,
        "prkcmprt": 180,
        "curParkCnt": 144,
        "difficulty": "상",
        "price_per_hour": 2000,
        "description": "장애물이나 벽면 충돌 우려가 전혀 없는 넓은 야외 노외주차장으로 전면 및 후진 주차 실습에 최적의 요건을 제공합니다.",
        "tags": [
            "야외 노외",
            "초보 환영",
            "넓은 구획"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.114243,
            "lng": 129.039582,
            "title": "부산역 북측 주차타워 인근 광역 버스 환승 정체 교차로",
            "desc": "대형 노선 버스들의 우회전 궤적이 넓어 주행 차량을 위협할 수 있으니 안전거리를 넓게 확보하십시오."
        }
    },
    {
        "id": 137,
        "prkplceNo": "PK-BUSAN-017",
        "prkplceNm": "부산역 역전 공영주차장",
        "latitude": 35.113198,
        "longitude": 129.040522,
        "prkcmprt": 200,
        "curParkCnt": 170,
        "difficulty": "하",
        "price_per_hour": 2400,
        "description": "상가 밀집 지역에 위치하여 주말 및 야간에 극도로 혼잡하며, 지하 램프 나선 코너가 좁아 기둥 사각지대에 주의해야 합니다.",
        "tags": [
            "나선형 램프",
            "만차 대기",
            "좁은 기둥"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.112958,
            "lng": 129.040202,
            "title": "부산역 역전 공영주차장 인근 택시 승강구역 차선 엉킴 지점",
            "desc": "픽업 및 대기 택시들이 하위 차선을 점유하여 급차선 변경 차량이 다수 발생합니다."
        }
    },
    {
        "id": 138,
        "prkplceNo": "PK-BUSAN-018",
        "prkplceNm": "부산역 중앙 주차타워",
        "latitude": 35.112502,
        "longitude": 129.042307,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "중",
        "price_per_hour": 2500,
        "description": "지상 단층 평면 주차장으로 앞뒤 주차 폭에 충분한 여유 공간이 있어 초보자가 대형 SUV나 승용차를 대기 수월합니다.",
        "tags": [
            "지상 노외",
            "초보 적극추천",
            "장애물 없음"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.112516,
            "lng": 129.041907,
            "title": "부산역 중앙 주차타워 인근 전통시장 입구 보행자 무단횡단",
            "desc": "유모차 및 고령의 보행자분들이 수시로 도로를 건너므로 시야 확보 및 상시 정지 준비 필수."
        }
    },
    {
        "id": 139,
        "prkplceNo": "PK-BUSAN-019",
        "prkplceNm": "부산역 야외 임시주차장",
        "latitude": 35.113009,
        "longitude": 129.044296,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "상",
        "price_per_hour": 1500,
        "description": "비즈니스 오피스 연계 주차장으로 주중 출퇴근 시간대에 다소 혼잡하지만 주차 규격선이 뚜렷하고 동선이 잘 정리되어 있습니다.",
        "tags": [
            "오피스 밀집",
            "표준 규격선",
            "수월한 출입"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.113271,
            "lng": 129.043994,
            "title": "부산역 야외 임시주차장 인근 지하차도 진출입로 병목 구간",
            "desc": "지하차도에서 지상으로 고속 합류하는 차량들의 돌출이 잦으니 비상등 점멸 대기하십시오."
        }
    },
    {
        "id": 140,
        "prkplceNo": "PK-BUSAN-020",
        "prkplceNm": "부산역 골목 노상주차장",
        "latitude": 35.11465,
        "longitude": 129.045546,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "하",
        "price_per_hour": 2000,
        "description": "한적하고 조용한 공원 옆 야외 주차장으로 주말 산책객 방문 시간대를 제외하면 상시 여유롭고 안전한 주차가 가능합니다.",
        "tags": [
            "공원 주차장",
            "지상 노외",
            "초보 추천"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.115044,
            "lng": 129.045475,
            "title": "부산역 골목 노상주차장 인근 화물 탑차 조업 및 하역 정차",
            "desc": "택배 차량 및 화물차가 주차장 램프 출구를 침범 정차하므로 넓은 사각지대를 조심하세요."
        }
    },
    {
        "id": 141,
        "prkplceNo": "PK-BUSAN-021",
        "prkplceNm": "해운대역 제1공영주차장",
        "latitude": 35.165,
        "longitude": 129.1616,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "하",
        "price_per_hour": 1500,
        "description": "넓고 쾌적한 지상 주차 공간으로 입출차 통로폭이 넓고 장애물이 없어 초보 운전자분들이 가장 편하게 이용할 수 있습니다.",
        "tags": [
            "초보 추천",
            "지상 평지",
            "진입 수월"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.1654,
            "lng": 129.1616,
            "title": "해운대역 제1공영주차장 인근 스쿨존 어린이 통행로",
            "desc": "등하교 시간 초등학생 통행량이 급증하므로 시속 20km 이하로 감속 운행하십시오."
        }
    },
    {
        "id": 142,
        "prkplceNo": "PK-BUSAN-022",
        "prkplceNm": "해운대역 제2공영주차장",
        "latitude": 35.165941,
        "longitude": 129.161402,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "중",
        "price_per_hour": 2000,
        "description": "오피스 상업 밀집지역 빌딩 지하 주차장으로 주차 구획은 표준 규격이나 기둥 사각지대가 존재하므로 서행하십시오.",
        "tags": [
            "지하 주차",
            "기둥 인근 서행",
            "주중 혼잡"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.166252,
            "lng": 129.161653,
            "title": "해운대역 제2공영주차장 인근 이면도로 불법 주정차 구역",
            "desc": "이면도로 양측에 불법 주정차가 심하여 양방향 교행이 불가능하니 양보 운전하십시오."
        }
    },
    {
        "id": 143,
        "prkplceNo": "PK-BUSAN-023",
        "prkplceNm": "해운대역 동측 노외주차장",
        "latitude": 35.166661,
        "longitude": 129.160425,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "상",
        "price_per_hour": 2400,
        "description": "진출입로 회전 구간과 램프폭이 다소 협소한 주차 빌딩입니다. 입출차 시 휠 긁힘과 범퍼 접촉에 특별히 유의해 주시기 바랍니다.",
        "tags": [
            "램프 협소",
            "급커브 주의",
            "출퇴근 혼잡"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.166746,
            "lng": 129.160816,
            "title": "해운대역 동측 노외주차장 인근 사거리 꼬리물기 상습 구간",
            "desc": "신호 변경 시 꼬리물기 차량 및 무리한 진입 차량이 잦아 추돌 우려가 큽니다."
        }
    },
    {
        "id": 144,
        "prkplceNo": "PK-BUSAN-024",
        "prkplceNm": "해운대역 서측 지하주차장",
        "latitude": 35.166699,
        "longitude": 129.159015,
        "prkcmprt": 120,
        "curParkCnt": 84,
        "difficulty": "하",
        "price_per_hour": 2500,
        "description": "도로변에 평행으로 주차하는 노상 구역입니다. 주행 중인 뒤쪽 차량들의 흐름을 보며 안전하게 진입을 시도하셔야 합니다.",
        "tags": [
            "평행 주차",
            "도로변 노상",
            "대기 정체"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.16652,
            "lng": 129.159373,
            "title": "해운대역 서측 지하주차장 인근 배달 이륜차 돌발 출몰 지역",
            "desc": "골목 코너 사각지대에서 오토바이가 급제동 없이 불쑥 튀어나올 수 있으니 방어운전 요망."
        }
    },
    {
        "id": 145,
        "prkplceNo": "PK-BUSAN-025",
        "prkplceNm": "해운대역 남측 노상주차장",
        "latitude": 35.165872,
        "longitude": 129.157817,
        "prkcmprt": 150,
        "curParkCnt": 112,
        "difficulty": "중",
        "price_per_hour": 1500,
        "description": "최신식 입체 주차타워로 차량용 엘리베이터 진입 시 타이어를 정렬하여 정교하게 조작해야 하며 출구 경사가 높은 편입니다.",
        "tags": [
            "주차타워",
            "넓은 진입로",
            "높은 출구 경사"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.165508,
            "lng": 129.157983,
            "title": "해운대역 남측 노상주차장 인근 일방통행 역주행 주의 지점",
            "desc": "착오로 일방통행로에 진입하려는 역주행 차량이 존재할 수 있으니 표지판을 엄수하십시오."
        }
    },
    {
        "id": 146,
        "prkplceNo": "PK-BUSAN-026",
        "prkplceNm": "해운대역 북측 주차타워",
        "latitude": 35.164431,
        "longitude": 129.157481,
        "prkcmprt": 180,
        "curParkCnt": 144,
        "difficulty": "상",
        "price_per_hour": 2000,
        "description": "장애물이나 벽면 충돌 우려가 전혀 없는 넓은 야외 노외주차장으로 전면 및 후진 주차 실습에 최적의 요건을 제공합니다.",
        "tags": [
            "야외 노외",
            "초보 환영",
            "넓은 구획"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.164043,
            "lng": 129.157382,
            "title": "해운대역 북측 주차타워 인근 광역 버스 환승 정체 교차로",
            "desc": "대형 노선 버스들의 우회전 궤적이 넓어 주행 차량을 위협할 수 있으니 안전거리를 넓게 확보하십시오."
        }
    },
    {
        "id": 147,
        "prkplceNo": "PK-BUSAN-027",
        "prkplceNm": "해운대역 역전 공영주차장",
        "latitude": 35.162998,
        "longitude": 129.158322,
        "prkcmprt": 200,
        "curParkCnt": 170,
        "difficulty": "하",
        "price_per_hour": 2400,
        "description": "상가 밀집 지역에 위치하여 주말 및 야간에 극도로 혼잡하며, 지하 램프 나선 코너가 좁아 기둥 사각지대에 주의해야 합니다.",
        "tags": [
            "나선형 램프",
            "만차 대기",
            "좁은 기둥"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.162758,
            "lng": 129.158002,
            "title": "해운대역 역전 공영주차장 인근 택시 승강구역 차선 엉킴 지점",
            "desc": "픽업 및 대기 택시들이 하위 차선을 점유하여 급차선 변경 차량이 다수 발생합니다."
        }
    },
    {
        "id": 148,
        "prkplceNo": "PK-BUSAN-028",
        "prkplceNm": "해운대역 중앙 주차타워",
        "latitude": 35.162302,
        "longitude": 129.160107,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "중",
        "price_per_hour": 2500,
        "description": "지상 단층 평면 주차장으로 앞뒤 주차 폭에 충분한 여유 공간이 있어 초보자가 대형 SUV나 승용차를 대기 수월합니다.",
        "tags": [
            "지상 노외",
            "초보 적극추천",
            "장애물 없음"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.162316,
            "lng": 129.159707,
            "title": "해운대역 중앙 주차타워 인근 전통시장 입구 보행자 무단횡단",
            "desc": "유모차 및 고령의 보행자분들이 수시로 도로를 건너므로 시야 확보 및 상시 정지 준비 필수."
        }
    },
    {
        "id": 149,
        "prkplceNo": "PK-BUSAN-029",
        "prkplceNm": "해운대역 야외 임시주차장",
        "latitude": 35.162809,
        "longitude": 129.162096,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "상",
        "price_per_hour": 1500,
        "description": "비즈니스 오피스 연계 주차장으로 주중 출퇴근 시간대에 다소 혼잡하지만 주차 규격선이 뚜렷하고 동선이 잘 정리되어 있습니다.",
        "tags": [
            "오피스 밀집",
            "표준 규격선",
            "수월한 출입"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.163071,
            "lng": 129.161794,
            "title": "해운대역 야외 임시주차장 인근 지하차도 진출입로 병목 구간",
            "desc": "지하차도에서 지상으로 고속 합류하는 차량들의 돌출이 잦으니 비상등 점멸 대기하십시오."
        }
    },
    {
        "id": 150,
        "prkplceNo": "PK-BUSAN-030",
        "prkplceNm": "해운대역 골목 노상주차장",
        "latitude": 35.16445,
        "longitude": 129.163346,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "하",
        "price_per_hour": 2000,
        "description": "한적하고 조용한 공원 옆 야외 주차장으로 주말 산책객 방문 시간대를 제외하면 상시 여유롭고 안전한 주차가 가능합니다.",
        "tags": [
            "공원 주차장",
            "지상 노외",
            "초보 추천"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.164844,
            "lng": 129.163275,
            "title": "해운대역 골목 노상주차장 인근 화물 탑차 조업 및 하역 정차",
            "desc": "택배 차량 및 화물차가 주차장 램프 출구를 침범 정차하므로 넓은 사각지대를 조심하세요."
        }
    },
    {
        "id": 151,
        "prkplceNo": "PK-BUSAN-031",
        "prkplceNm": "남포동 제1공영주차장",
        "latitude": 35.0967,
        "longitude": 129.0321,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "하",
        "price_per_hour": 1500,
        "description": "넓고 쾌적한 지상 주차 공간으로 입출차 통로폭이 넓고 장애물이 없어 초보 운전자분들이 가장 편하게 이용할 수 있습니다.",
        "tags": [
            "초보 추천",
            "지상 평지",
            "진입 수월"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.0971,
            "lng": 129.0321,
            "title": "남포동 제1공영주차장 인근 스쿨존 어린이 통행로",
            "desc": "등하교 시간 초등학생 통행량이 급증하므로 시속 20km 이하로 감속 운행하십시오."
        }
    },
    {
        "id": 152,
        "prkplceNo": "PK-BUSAN-032",
        "prkplceNm": "남포동 제2공영주차장",
        "latitude": 35.097641,
        "longitude": 129.031902,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "중",
        "price_per_hour": 2000,
        "description": "오피스 상업 밀집지역 빌딩 지하 주차장으로 주차 구획은 표준 규격이나 기둥 사각지대가 존재하므로 서행하십시오.",
        "tags": [
            "지하 주차",
            "기둥 인근 서행",
            "주중 혼잡"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.097952,
            "lng": 129.032153,
            "title": "남포동 제2공영주차장 인근 이면도로 불법 주정차 구역",
            "desc": "이면도로 양측에 불법 주정차가 심하여 양방향 교행이 불가능하니 양보 운전하십시오."
        }
    },
    {
        "id": 153,
        "prkplceNo": "PK-BUSAN-033",
        "prkplceNm": "남포동 동측 노외주차장",
        "latitude": 35.098361,
        "longitude": 129.030925,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "상",
        "price_per_hour": 2400,
        "description": "진출입로 회전 구간과 램프폭이 다소 협소한 주차 빌딩입니다. 입출차 시 휠 긁힘과 범퍼 접촉에 특별히 유의해 주시기 바랍니다.",
        "tags": [
            "램프 협소",
            "급커브 주의",
            "출퇴근 혼잡"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.098446,
            "lng": 129.031316,
            "title": "남포동 동측 노외주차장 인근 사거리 꼬리물기 상습 구간",
            "desc": "신호 변경 시 꼬리물기 차량 및 무리한 진입 차량이 잦아 추돌 우려가 큽니다."
        }
    },
    {
        "id": 154,
        "prkplceNo": "PK-BUSAN-034",
        "prkplceNm": "남포동 서측 지하주차장",
        "latitude": 35.098399,
        "longitude": 129.029515,
        "prkcmprt": 120,
        "curParkCnt": 84,
        "difficulty": "하",
        "price_per_hour": 2500,
        "description": "도로변에 평행으로 주차하는 노상 구역입니다. 주행 중인 뒤쪽 차량들의 흐름을 보며 안전하게 진입을 시도하셔야 합니다.",
        "tags": [
            "평행 주차",
            "도로변 노상",
            "대기 정체"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.09822,
            "lng": 129.029873,
            "title": "남포동 서측 지하주차장 인근 배달 이륜차 돌발 출몰 지역",
            "desc": "골목 코너 사각지대에서 오토바이가 급제동 없이 불쑥 튀어나올 수 있으니 방어운전 요망."
        }
    },
    {
        "id": 155,
        "prkplceNo": "PK-BUSAN-035",
        "prkplceNm": "남포동 남측 노상주차장",
        "latitude": 35.097572,
        "longitude": 129.028317,
        "prkcmprt": 150,
        "curParkCnt": 112,
        "difficulty": "중",
        "price_per_hour": 1500,
        "description": "최신식 입체 주차타워로 차량용 엘리베이터 진입 시 타이어를 정렬하여 정교하게 조작해야 하며 출구 경사가 높은 편입니다.",
        "tags": [
            "주차타워",
            "넓은 진입로",
            "높은 출구 경사"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.097208,
            "lng": 129.028483,
            "title": "남포동 남측 노상주차장 인근 일방통행 역주행 주의 지점",
            "desc": "착오로 일방통행로에 진입하려는 역주행 차량이 존재할 수 있으니 표지판을 엄수하십시오."
        }
    },
    {
        "id": 156,
        "prkplceNo": "PK-BUSAN-036",
        "prkplceNm": "남포동 북측 주차타워",
        "latitude": 35.096131,
        "longitude": 129.027981,
        "prkcmprt": 180,
        "curParkCnt": 144,
        "difficulty": "상",
        "price_per_hour": 2000,
        "description": "장애물이나 벽면 충돌 우려가 전혀 없는 넓은 야외 노외주차장으로 전면 및 후진 주차 실습에 최적의 요건을 제공합니다.",
        "tags": [
            "야외 노외",
            "초보 환영",
            "넓은 구획"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.095743,
            "lng": 129.027882,
            "title": "남포동 북측 주차타워 인근 광역 버스 환승 정체 교차로",
            "desc": "대형 노선 버스들의 우회전 궤적이 넓어 주행 차량을 위협할 수 있으니 안전거리를 넓게 확보하십시오."
        }
    },
    {
        "id": 157,
        "prkplceNo": "PK-BUSAN-037",
        "prkplceNm": "남포동 역전 공영주차장",
        "latitude": 35.094698,
        "longitude": 129.028822,
        "prkcmprt": 200,
        "curParkCnt": 170,
        "difficulty": "하",
        "price_per_hour": 2400,
        "description": "상가 밀집 지역에 위치하여 주말 및 야간에 극도로 혼잡하며, 지하 램프 나선 코너가 좁아 기둥 사각지대에 주의해야 합니다.",
        "tags": [
            "나선형 램프",
            "만차 대기",
            "좁은 기둥"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.094458,
            "lng": 129.028502,
            "title": "남포동 역전 공영주차장 인근 택시 승강구역 차선 엉킴 지점",
            "desc": "픽업 및 대기 택시들이 하위 차선을 점유하여 급차선 변경 차량이 다수 발생합니다."
        }
    },
    {
        "id": 158,
        "prkplceNo": "PK-BUSAN-038",
        "prkplceNm": "남포동 중앙 주차타워",
        "latitude": 35.094002,
        "longitude": 129.030607,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "중",
        "price_per_hour": 2500,
        "description": "지상 단층 평면 주차장으로 앞뒤 주차 폭에 충분한 여유 공간이 있어 초보자가 대형 SUV나 승용차를 대기 수월합니다.",
        "tags": [
            "지상 노외",
            "초보 적극추천",
            "장애물 없음"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.094016,
            "lng": 129.030207,
            "title": "남포동 중앙 주차타워 인근 전통시장 입구 보행자 무단횡단",
            "desc": "유모차 및 고령의 보행자분들이 수시로 도로를 건너므로 시야 확보 및 상시 정지 준비 필수."
        }
    },
    {
        "id": 159,
        "prkplceNo": "PK-BUSAN-039",
        "prkplceNm": "남포동 야외 임시주차장",
        "latitude": 35.094509,
        "longitude": 129.032596,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "상",
        "price_per_hour": 1500,
        "description": "비즈니스 오피스 연계 주차장으로 주중 출퇴근 시간대에 다소 혼잡하지만 주차 규격선이 뚜렷하고 동선이 잘 정리되어 있습니다.",
        "tags": [
            "오피스 밀집",
            "표준 규격선",
            "수월한 출입"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.094771,
            "lng": 129.032294,
            "title": "남포동 야외 임시주차장 인근 지하차도 진출입로 병목 구간",
            "desc": "지하차도에서 지상으로 고속 합류하는 차량들의 돌출이 잦으니 비상등 점멸 대기하십시오."
        }
    },
    {
        "id": 160,
        "prkplceNo": "PK-BUSAN-040",
        "prkplceNm": "남포동 골목 노상주차장",
        "latitude": 35.09615,
        "longitude": 129.033846,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "하",
        "price_per_hour": 2000,
        "description": "한적하고 조용한 공원 옆 야외 주차장으로 주말 산책객 방문 시간대를 제외하면 상시 여유롭고 안전한 주차가 가능합니다.",
        "tags": [
            "공원 주차장",
            "지상 노외",
            "초보 추천"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.096544,
            "lng": 129.033775,
            "title": "남포동 골목 노상주차장 인근 화물 탑차 조업 및 하역 정차",
            "desc": "택배 차량 및 화물차가 주차장 램프 출구를 침범 정차하므로 넓은 사각지대를 조심하세요."
        }
    },
    {
        "id": 161,
        "prkplceNo": "PK-BUSAN-041",
        "prkplceNm": "부산대역 제1공영주차장",
        "latitude": 35.2302,
        "longitude": 129.0841,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "하",
        "price_per_hour": 1500,
        "description": "넓고 쾌적한 지상 주차 공간으로 입출차 통로폭이 넓고 장애물이 없어 초보 운전자분들이 가장 편하게 이용할 수 있습니다.",
        "tags": [
            "초보 추천",
            "지상 평지",
            "진입 수월"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.2306,
            "lng": 129.0841,
            "title": "부산대역 제1공영주차장 인근 스쿨존 어린이 통행로",
            "desc": "등하교 시간 초등학생 통행량이 급증하므로 시속 20km 이하로 감속 운행하십시오."
        }
    },
    {
        "id": 162,
        "prkplceNo": "PK-BUSAN-042",
        "prkplceNm": "부산대역 제2공영주차장",
        "latitude": 35.231141,
        "longitude": 129.083902,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "중",
        "price_per_hour": 2000,
        "description": "오피스 상업 밀집지역 빌딩 지하 주차장으로 주차 구획은 표준 규격이나 기둥 사각지대가 존재하므로 서행하십시오.",
        "tags": [
            "지하 주차",
            "기둥 인근 서행",
            "주중 혼잡"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.231452,
            "lng": 129.084153,
            "title": "부산대역 제2공영주차장 인근 이면도로 불법 주정차 구역",
            "desc": "이면도로 양측에 불법 주정차가 심하여 양방향 교행이 불가능하니 양보 운전하십시오."
        }
    },
    {
        "id": 163,
        "prkplceNo": "PK-BUSAN-043",
        "prkplceNm": "부산대역 동측 노외주차장",
        "latitude": 35.231861,
        "longitude": 129.082925,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "상",
        "price_per_hour": 2400,
        "description": "진출입로 회전 구간과 램프폭이 다소 협소한 주차 빌딩입니다. 입출차 시 휠 긁힘과 범퍼 접촉에 특별히 유의해 주시기 바랍니다.",
        "tags": [
            "램프 협소",
            "급커브 주의",
            "출퇴근 혼잡"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.231946,
            "lng": 129.083316,
            "title": "부산대역 동측 노외주차장 인근 사거리 꼬리물기 상습 구간",
            "desc": "신호 변경 시 꼬리물기 차량 및 무리한 진입 차량이 잦아 추돌 우려가 큽니다."
        }
    },
    {
        "id": 164,
        "prkplceNo": "PK-BUSAN-044",
        "prkplceNm": "부산대역 서측 지하주차장",
        "latitude": 35.231899,
        "longitude": 129.081515,
        "prkcmprt": 120,
        "curParkCnt": 84,
        "difficulty": "하",
        "price_per_hour": 2500,
        "description": "도로변에 평행으로 주차하는 노상 구역입니다. 주행 중인 뒤쪽 차량들의 흐름을 보며 안전하게 진입을 시도하셔야 합니다.",
        "tags": [
            "평행 주차",
            "도로변 노상",
            "대기 정체"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.23172,
            "lng": 129.081873,
            "title": "부산대역 서측 지하주차장 인근 배달 이륜차 돌발 출몰 지역",
            "desc": "골목 코너 사각지대에서 오토바이가 급제동 없이 불쑥 튀어나올 수 있으니 방어운전 요망."
        }
    },
    {
        "id": 165,
        "prkplceNo": "PK-BUSAN-045",
        "prkplceNm": "부산대역 남측 노상주차장",
        "latitude": 35.231072,
        "longitude": 129.080317,
        "prkcmprt": 150,
        "curParkCnt": 112,
        "difficulty": "중",
        "price_per_hour": 1500,
        "description": "최신식 입체 주차타워로 차량용 엘리베이터 진입 시 타이어를 정렬하여 정교하게 조작해야 하며 출구 경사가 높은 편입니다.",
        "tags": [
            "주차타워",
            "넓은 진입로",
            "높은 출구 경사"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.230708,
            "lng": 129.080483,
            "title": "부산대역 남측 노상주차장 인근 일방통행 역주행 주의 지점",
            "desc": "착오로 일방통행로에 진입하려는 역주행 차량이 존재할 수 있으니 표지판을 엄수하십시오."
        }
    },
    {
        "id": 166,
        "prkplceNo": "PK-BUSAN-046",
        "prkplceNm": "부산대역 북측 주차타워",
        "latitude": 35.229631,
        "longitude": 129.079981,
        "prkcmprt": 180,
        "curParkCnt": 144,
        "difficulty": "상",
        "price_per_hour": 2000,
        "description": "장애물이나 벽면 충돌 우려가 전혀 없는 넓은 야외 노외주차장으로 전면 및 후진 주차 실습에 최적의 요건을 제공합니다.",
        "tags": [
            "야외 노외",
            "초보 환영",
            "넓은 구획"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.229243,
            "lng": 129.079882,
            "title": "부산대역 북측 주차타워 인근 광역 버스 환승 정체 교차로",
            "desc": "대형 노선 버스들의 우회전 궤적이 넓어 주행 차량을 위협할 수 있으니 안전거리를 넓게 확보하십시오."
        }
    },
    {
        "id": 167,
        "prkplceNo": "PK-BUSAN-047",
        "prkplceNm": "부산대역 역전 공영주차장",
        "latitude": 35.228198,
        "longitude": 129.080822,
        "prkcmprt": 200,
        "curParkCnt": 170,
        "difficulty": "하",
        "price_per_hour": 2400,
        "description": "상가 밀집 지역에 위치하여 주말 및 야간에 극도로 혼잡하며, 지하 램프 나선 코너가 좁아 기둥 사각지대에 주의해야 합니다.",
        "tags": [
            "나선형 램프",
            "만차 대기",
            "좁은 기둥"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.227958,
            "lng": 129.080502,
            "title": "부산대역 역전 공영주차장 인근 택시 승강구역 차선 엉킴 지점",
            "desc": "픽업 및 대기 택시들이 하위 차선을 점유하여 급차선 변경 차량이 다수 발생합니다."
        }
    },
    {
        "id": 168,
        "prkplceNo": "PK-BUSAN-048",
        "prkplceNm": "부산대역 중앙 주차타워",
        "latitude": 35.227502,
        "longitude": 129.082607,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "중",
        "price_per_hour": 2500,
        "description": "지상 단층 평면 주차장으로 앞뒤 주차 폭에 충분한 여유 공간이 있어 초보자가 대형 SUV나 승용차를 대기 수월합니다.",
        "tags": [
            "지상 노외",
            "초보 적극추천",
            "장애물 없음"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.227516,
            "lng": 129.082207,
            "title": "부산대역 중앙 주차타워 인근 전통시장 입구 보행자 무단횡단",
            "desc": "유모차 및 고령의 보행자분들이 수시로 도로를 건너므로 시야 확보 및 상시 정지 준비 필수."
        }
    },
    {
        "id": 169,
        "prkplceNo": "PK-BUSAN-049",
        "prkplceNm": "부산대역 야외 임시주차장",
        "latitude": 35.228009,
        "longitude": 129.084596,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "상",
        "price_per_hour": 1500,
        "description": "비즈니스 오피스 연계 주차장으로 주중 출퇴근 시간대에 다소 혼잡하지만 주차 규격선이 뚜렷하고 동선이 잘 정리되어 있습니다.",
        "tags": [
            "오피스 밀집",
            "표준 규격선",
            "수월한 출입"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.228271,
            "lng": 129.084294,
            "title": "부산대역 야외 임시주차장 인근 지하차도 진출입로 병목 구간",
            "desc": "지하차도에서 지상으로 고속 합류하는 차량들의 돌출이 잦으니 비상등 점멸 대기하십시오."
        }
    },
    {
        "id": 170,
        "prkplceNo": "PK-BUSAN-050",
        "prkplceNm": "부산대역 골목 노상주차장",
        "latitude": 35.22965,
        "longitude": 129.085846,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "하",
        "price_per_hour": 2000,
        "description": "한적하고 조용한 공원 옆 야외 주차장으로 주말 산책객 방문 시간대를 제외하면 상시 여유롭고 안전한 주차가 가능합니다.",
        "tags": [
            "공원 주차장",
            "지상 노외",
            "초보 추천"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.230044,
            "lng": 129.085775,
            "title": "부산대역 골목 노상주차장 인근 화물 탑차 조업 및 하역 정차",
            "desc": "택배 차량 및 화물차가 주차장 램프 출구를 침범 정차하므로 넓은 사각지대를 조심하세요."
        }
    },
    {
        "id": 171,
        "prkplceNo": "PK-BUSAN-051",
        "prkplceNm": "광안리 제1공영주차장",
        "latitude": 35.158,
        "longitude": 129.1116,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "하",
        "price_per_hour": 1500,
        "description": "넓고 쾌적한 지상 주차 공간으로 입출차 통로폭이 넓고 장애물이 없어 초보 운전자분들이 가장 편하게 이용할 수 있습니다.",
        "tags": [
            "초보 추천",
            "지상 평지",
            "진입 수월"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.1584,
            "lng": 129.1116,
            "title": "광안리 제1공영주차장 인근 스쿨존 어린이 통행로",
            "desc": "등하교 시간 초등학생 통행량이 급증하므로 시속 20km 이하로 감속 운행하십시오."
        }
    },
    {
        "id": 172,
        "prkplceNo": "PK-BUSAN-052",
        "prkplceNm": "광안리 제2공영주차장",
        "latitude": 35.158941,
        "longitude": 129.111402,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "중",
        "price_per_hour": 2000,
        "description": "오피스 상업 밀집지역 빌딩 지하 주차장으로 주차 구획은 표준 규격이나 기둥 사각지대가 존재하므로 서행하십시오.",
        "tags": [
            "지하 주차",
            "기둥 인근 서행",
            "주중 혼잡"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.159252,
            "lng": 129.111653,
            "title": "광안리 제2공영주차장 인근 이면도로 불법 주정차 구역",
            "desc": "이면도로 양측에 불법 주정차가 심하여 양방향 교행이 불가능하니 양보 운전하십시오."
        }
    },
    {
        "id": 173,
        "prkplceNo": "PK-BUSAN-053",
        "prkplceNm": "광안리 동측 노외주차장",
        "latitude": 35.159661,
        "longitude": 129.110425,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "상",
        "price_per_hour": 2400,
        "description": "진출입로 회전 구간과 램프폭이 다소 협소한 주차 빌딩입니다. 입출차 시 휠 긁힘과 범퍼 접촉에 특별히 유의해 주시기 바랍니다.",
        "tags": [
            "램프 협소",
            "급커브 주의",
            "출퇴근 혼잡"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.159746,
            "lng": 129.110816,
            "title": "광안리 동측 노외주차장 인근 사거리 꼬리물기 상습 구간",
            "desc": "신호 변경 시 꼬리물기 차량 및 무리한 진입 차량이 잦아 추돌 우려가 큽니다."
        }
    },
    {
        "id": 174,
        "prkplceNo": "PK-BUSAN-054",
        "prkplceNm": "광안리 서측 지하주차장",
        "latitude": 35.159699,
        "longitude": 129.109015,
        "prkcmprt": 120,
        "curParkCnt": 84,
        "difficulty": "하",
        "price_per_hour": 2500,
        "description": "도로변에 평행으로 주차하는 노상 구역입니다. 주행 중인 뒤쪽 차량들의 흐름을 보며 안전하게 진입을 시도하셔야 합니다.",
        "tags": [
            "평행 주차",
            "도로변 노상",
            "대기 정체"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.15952,
            "lng": 129.109373,
            "title": "광안리 서측 지하주차장 인근 배달 이륜차 돌발 출몰 지역",
            "desc": "골목 코너 사각지대에서 오토바이가 급제동 없이 불쑥 튀어나올 수 있으니 방어운전 요망."
        }
    },
    {
        "id": 175,
        "prkplceNo": "PK-BUSAN-055",
        "prkplceNm": "광안리 남측 노상주차장",
        "latitude": 35.158872,
        "longitude": 129.107817,
        "prkcmprt": 150,
        "curParkCnt": 112,
        "difficulty": "중",
        "price_per_hour": 1500,
        "description": "최신식 입체 주차타워로 차량용 엘리베이터 진입 시 타이어를 정렬하여 정교하게 조작해야 하며 출구 경사가 높은 편입니다.",
        "tags": [
            "주차타워",
            "넓은 진입로",
            "높은 출구 경사"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.158508,
            "lng": 129.107983,
            "title": "광안리 남측 노상주차장 인근 일방통행 역주행 주의 지점",
            "desc": "착오로 일방통행로에 진입하려는 역주행 차량이 존재할 수 있으니 표지판을 엄수하십시오."
        }
    },
    {
        "id": 176,
        "prkplceNo": "PK-BUSAN-056",
        "prkplceNm": "광안리 북측 주차타워",
        "latitude": 35.157431,
        "longitude": 129.107481,
        "prkcmprt": 180,
        "curParkCnt": 144,
        "difficulty": "상",
        "price_per_hour": 2000,
        "description": "장애물이나 벽면 충돌 우려가 전혀 없는 넓은 야외 노외주차장으로 전면 및 후진 주차 실습에 최적의 요건을 제공합니다.",
        "tags": [
            "야외 노외",
            "초보 환영",
            "넓은 구획"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.157043,
            "lng": 129.107382,
            "title": "광안리 북측 주차타워 인근 광역 버스 환승 정체 교차로",
            "desc": "대형 노선 버스들의 우회전 궤적이 넓어 주행 차량을 위협할 수 있으니 안전거리를 넓게 확보하십시오."
        }
    },
    {
        "id": 177,
        "prkplceNo": "PK-BUSAN-057",
        "prkplceNm": "광안리 역전 공영주차장",
        "latitude": 35.155998,
        "longitude": 129.108322,
        "prkcmprt": 200,
        "curParkCnt": 170,
        "difficulty": "하",
        "price_per_hour": 2400,
        "description": "상가 밀집 지역에 위치하여 주말 및 야간에 극도로 혼잡하며, 지하 램프 나선 코너가 좁아 기둥 사각지대에 주의해야 합니다.",
        "tags": [
            "나선형 램프",
            "만차 대기",
            "좁은 기둥"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.155758,
            "lng": 129.108002,
            "title": "광안리 역전 공영주차장 인근 택시 승강구역 차선 엉킴 지점",
            "desc": "픽업 및 대기 택시들이 하위 차선을 점유하여 급차선 변경 차량이 다수 발생합니다."
        }
    },
    {
        "id": 178,
        "prkplceNo": "PK-BUSAN-058",
        "prkplceNm": "광안리 중앙 주차타워",
        "latitude": 35.155302,
        "longitude": 129.110107,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "중",
        "price_per_hour": 2500,
        "description": "지상 단층 평면 주차장으로 앞뒤 주차 폭에 충분한 여유 공간이 있어 초보자가 대형 SUV나 승용차를 대기 수월합니다.",
        "tags": [
            "지상 노외",
            "초보 적극추천",
            "장애물 없음"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.155316,
            "lng": 129.109707,
            "title": "광안리 중앙 주차타워 인근 전통시장 입구 보행자 무단횡단",
            "desc": "유모차 및 고령의 보행자분들이 수시로 도로를 건너므로 시야 확보 및 상시 정지 준비 필수."
        }
    },
    {
        "id": 179,
        "prkplceNo": "PK-BUSAN-059",
        "prkplceNm": "광안리 야외 임시주차장",
        "latitude": 35.155809,
        "longitude": 129.112096,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "상",
        "price_per_hour": 1500,
        "description": "비즈니스 오피스 연계 주차장으로 주중 출퇴근 시간대에 다소 혼잡하지만 주차 규격선이 뚜렷하고 동선이 잘 정리되어 있습니다.",
        "tags": [
            "오피스 밀집",
            "표준 규격선",
            "수월한 출입"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.156071,
            "lng": 129.111794,
            "title": "광안리 야외 임시주차장 인근 지하차도 진출입로 병목 구간",
            "desc": "지하차도에서 지상으로 고속 합류하는 차량들의 돌출이 잦으니 비상등 점멸 대기하십시오."
        }
    },
    {
        "id": 180,
        "prkplceNo": "PK-BUSAN-060",
        "prkplceNm": "광안리 골목 노상주차장",
        "latitude": 35.15745,
        "longitude": 129.113346,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "하",
        "price_per_hour": 2000,
        "description": "한적하고 조용한 공원 옆 야외 주차장으로 주말 산책객 방문 시간대를 제외하면 상시 여유롭고 안전한 주차가 가능합니다.",
        "tags": [
            "공원 주차장",
            "지상 노외",
            "초보 추천"
        ],
        "region": "부산",
        "dangerZone": {
            "lat": 35.157844,
            "lng": 129.113275,
            "title": "광안리 골목 노상주차장 인근 화물 탑차 조업 및 하역 정차",
            "desc": "택배 차량 및 화물차가 주차장 램프 출구를 침범 정차하므로 넓은 사각지대를 조심하세요."
        }
    },
    {
        "id": 181,
        "prkplceNo": "PK-DAEGU-001",
        "prkplceNm": "동성로 제1공영주차장",
        "latitude": 35.8714,
        "longitude": 128.5959,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "하",
        "price_per_hour": 1500,
        "description": "넓고 쾌적한 지상 주차 공간으로 입출차 통로폭이 넓고 장애물이 없어 초보 운전자분들이 가장 편하게 이용할 수 있습니다.",
        "tags": [
            "초보 추천",
            "지상 평지",
            "진입 수월"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.8718,
            "lng": 128.5959,
            "title": "동성로 제1공영주차장 인근 스쿨존 어린이 통행로",
            "desc": "등하교 시간 초등학생 통행량이 급증하므로 시속 20km 이하로 감속 운행하십시오."
        }
    },
    {
        "id": 182,
        "prkplceNo": "PK-DAEGU-002",
        "prkplceNm": "동성로 제2공영주차장",
        "latitude": 35.872341,
        "longitude": 128.595702,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "중",
        "price_per_hour": 2000,
        "description": "오피스 상업 밀집지역 빌딩 지하 주차장으로 주차 구획은 표준 규격이나 기둥 사각지대가 존재하므로 서행하십시오.",
        "tags": [
            "지하 주차",
            "기둥 인근 서행",
            "주중 혼잡"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.872652,
            "lng": 128.595953,
            "title": "동성로 제2공영주차장 인근 이면도로 불법 주정차 구역",
            "desc": "이면도로 양측에 불법 주정차가 심하여 양방향 교행이 불가능하니 양보 운전하십시오."
        }
    },
    {
        "id": 183,
        "prkplceNo": "PK-DAEGU-003",
        "prkplceNm": "동성로 동측 노외주차장",
        "latitude": 35.873061,
        "longitude": 128.594725,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "상",
        "price_per_hour": 2400,
        "description": "진출입로 회전 구간과 램프폭이 다소 협소한 주차 빌딩입니다. 입출차 시 휠 긁힘과 범퍼 접촉에 특별히 유의해 주시기 바랍니다.",
        "tags": [
            "램프 협소",
            "급커브 주의",
            "출퇴근 혼잡"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.873146,
            "lng": 128.595116,
            "title": "동성로 동측 노외주차장 인근 사거리 꼬리물기 상습 구간",
            "desc": "신호 변경 시 꼬리물기 차량 및 무리한 진입 차량이 잦아 추돌 우려가 큽니다."
        }
    },
    {
        "id": 184,
        "prkplceNo": "PK-DAEGU-004",
        "prkplceNm": "동성로 서측 지하주차장",
        "latitude": 35.873099,
        "longitude": 128.593315,
        "prkcmprt": 120,
        "curParkCnt": 84,
        "difficulty": "하",
        "price_per_hour": 2500,
        "description": "도로변에 평행으로 주차하는 노상 구역입니다. 주행 중인 뒤쪽 차량들의 흐름을 보며 안전하게 진입을 시도하셔야 합니다.",
        "tags": [
            "평행 주차",
            "도로변 노상",
            "대기 정체"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.87292,
            "lng": 128.593673,
            "title": "동성로 서측 지하주차장 인근 배달 이륜차 돌발 출몰 지역",
            "desc": "골목 코너 사각지대에서 오토바이가 급제동 없이 불쑥 튀어나올 수 있으니 방어운전 요망."
        }
    },
    {
        "id": 185,
        "prkplceNo": "PK-DAEGU-005",
        "prkplceNm": "동성로 남측 노상주차장",
        "latitude": 35.872272,
        "longitude": 128.592117,
        "prkcmprt": 150,
        "curParkCnt": 112,
        "difficulty": "중",
        "price_per_hour": 1500,
        "description": "최신식 입체 주차타워로 차량용 엘리베이터 진입 시 타이어를 정렬하여 정교하게 조작해야 하며 출구 경사가 높은 편입니다.",
        "tags": [
            "주차타워",
            "넓은 진입로",
            "높은 출구 경사"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.871908,
            "lng": 128.592283,
            "title": "동성로 남측 노상주차장 인근 일방통행 역주행 주의 지점",
            "desc": "착오로 일방통행로에 진입하려는 역주행 차량이 존재할 수 있으니 표지판을 엄수하십시오."
        }
    },
    {
        "id": 186,
        "prkplceNo": "PK-DAEGU-006",
        "prkplceNm": "동성로 북측 주차타워",
        "latitude": 35.870831,
        "longitude": 128.591781,
        "prkcmprt": 180,
        "curParkCnt": 144,
        "difficulty": "상",
        "price_per_hour": 2000,
        "description": "장애물이나 벽면 충돌 우려가 전혀 없는 넓은 야외 노외주차장으로 전면 및 후진 주차 실습에 최적의 요건을 제공합니다.",
        "tags": [
            "야외 노외",
            "초보 환영",
            "넓은 구획"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.870443,
            "lng": 128.591682,
            "title": "동성로 북측 주차타워 인근 광역 버스 환승 정체 교차로",
            "desc": "대형 노선 버스들의 우회전 궤적이 넓어 주행 차량을 위협할 수 있으니 안전거리를 넓게 확보하십시오."
        }
    },
    {
        "id": 187,
        "prkplceNo": "PK-DAEGU-007",
        "prkplceNm": "동성로 역전 공영주차장",
        "latitude": 35.869398,
        "longitude": 128.592622,
        "prkcmprt": 200,
        "curParkCnt": 170,
        "difficulty": "하",
        "price_per_hour": 2400,
        "description": "상가 밀집 지역에 위치하여 주말 및 야간에 극도로 혼잡하며, 지하 램프 나선 코너가 좁아 기둥 사각지대에 주의해야 합니다.",
        "tags": [
            "나선형 램프",
            "만차 대기",
            "좁은 기둥"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.869158,
            "lng": 128.592302,
            "title": "동성로 역전 공영주차장 인근 택시 승강구역 차선 엉킴 지점",
            "desc": "픽업 및 대기 택시들이 하위 차선을 점유하여 급차선 변경 차량이 다수 발생합니다."
        }
    },
    {
        "id": 188,
        "prkplceNo": "PK-DAEGU-008",
        "prkplceNm": "동성로 중앙 주차타워",
        "latitude": 35.868702,
        "longitude": 128.594407,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "중",
        "price_per_hour": 2500,
        "description": "지상 단층 평면 주차장으로 앞뒤 주차 폭에 충분한 여유 공간이 있어 초보자가 대형 SUV나 승용차를 대기 수월합니다.",
        "tags": [
            "지상 노외",
            "초보 적극추천",
            "장애물 없음"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.868716,
            "lng": 128.594007,
            "title": "동성로 중앙 주차타워 인근 전통시장 입구 보행자 무단횡단",
            "desc": "유모차 및 고령의 보행자분들이 수시로 도로를 건너므로 시야 확보 및 상시 정지 준비 필수."
        }
    },
    {
        "id": 189,
        "prkplceNo": "PK-DAEGU-009",
        "prkplceNm": "동성로 야외 임시주차장",
        "latitude": 35.869209,
        "longitude": 128.596396,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "상",
        "price_per_hour": 1500,
        "description": "비즈니스 오피스 연계 주차장으로 주중 출퇴근 시간대에 다소 혼잡하지만 주차 규격선이 뚜렷하고 동선이 잘 정리되어 있습니다.",
        "tags": [
            "오피스 밀집",
            "표준 규격선",
            "수월한 출입"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.869471,
            "lng": 128.596094,
            "title": "동성로 야외 임시주차장 인근 지하차도 진출입로 병목 구간",
            "desc": "지하차도에서 지상으로 고속 합류하는 차량들의 돌출이 잦으니 비상등 점멸 대기하십시오."
        }
    },
    {
        "id": 190,
        "prkplceNo": "PK-DAEGU-010",
        "prkplceNm": "동성로 골목 노상주차장",
        "latitude": 35.87085,
        "longitude": 128.597646,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "하",
        "price_per_hour": 2000,
        "description": "한적하고 조용한 공원 옆 야외 주차장으로 주말 산책객 방문 시간대를 제외하면 상시 여유롭고 안전한 주차가 가능합니다.",
        "tags": [
            "공원 주차장",
            "지상 노외",
            "초보 추천"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.871244,
            "lng": 128.597575,
            "title": "동성로 골목 노상주차장 인근 화물 탑차 조업 및 하역 정차",
            "desc": "택배 차량 및 화물차가 주차장 램프 출구를 침범 정차하므로 넓은 사각지대를 조심하세요."
        }
    },
    {
        "id": 191,
        "prkplceNo": "PK-DAEGU-011",
        "prkplceNm": "대구역 제1공영주차장",
        "latitude": 35.8797,
        "longitude": 128.5953,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "하",
        "price_per_hour": 1500,
        "description": "넓고 쾌적한 지상 주차 공간으로 입출차 통로폭이 넓고 장애물이 없어 초보 운전자분들이 가장 편하게 이용할 수 있습니다.",
        "tags": [
            "초보 추천",
            "지상 평지",
            "진입 수월"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.8801,
            "lng": 128.5953,
            "title": "대구역 제1공영주차장 인근 스쿨존 어린이 통행로",
            "desc": "등하교 시간 초등학생 통행량이 급증하므로 시속 20km 이하로 감속 운행하십시오."
        }
    },
    {
        "id": 192,
        "prkplceNo": "PK-DAEGU-012",
        "prkplceNm": "대구역 제2공영주차장",
        "latitude": 35.880641,
        "longitude": 128.595102,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "중",
        "price_per_hour": 2000,
        "description": "오피스 상업 밀집지역 빌딩 지하 주차장으로 주차 구획은 표준 규격이나 기둥 사각지대가 존재하므로 서행하십시오.",
        "tags": [
            "지하 주차",
            "기둥 인근 서행",
            "주중 혼잡"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.880952,
            "lng": 128.595353,
            "title": "대구역 제2공영주차장 인근 이면도로 불법 주정차 구역",
            "desc": "이면도로 양측에 불법 주정차가 심하여 양방향 교행이 불가능하니 양보 운전하십시오."
        }
    },
    {
        "id": 193,
        "prkplceNo": "PK-DAEGU-013",
        "prkplceNm": "대구역 동측 노외주차장",
        "latitude": 35.881361,
        "longitude": 128.594125,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "상",
        "price_per_hour": 2400,
        "description": "진출입로 회전 구간과 램프폭이 다소 협소한 주차 빌딩입니다. 입출차 시 휠 긁힘과 범퍼 접촉에 특별히 유의해 주시기 바랍니다.",
        "tags": [
            "램프 협소",
            "급커브 주의",
            "출퇴근 혼잡"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.881446,
            "lng": 128.594516,
            "title": "대구역 동측 노외주차장 인근 사거리 꼬리물기 상습 구간",
            "desc": "신호 변경 시 꼬리물기 차량 및 무리한 진입 차량이 잦아 추돌 우려가 큽니다."
        }
    },
    {
        "id": 194,
        "prkplceNo": "PK-DAEGU-014",
        "prkplceNm": "대구역 서측 지하주차장",
        "latitude": 35.881399,
        "longitude": 128.592715,
        "prkcmprt": 120,
        "curParkCnt": 84,
        "difficulty": "하",
        "price_per_hour": 2500,
        "description": "도로변에 평행으로 주차하는 노상 구역입니다. 주행 중인 뒤쪽 차량들의 흐름을 보며 안전하게 진입을 시도하셔야 합니다.",
        "tags": [
            "평행 주차",
            "도로변 노상",
            "대기 정체"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.88122,
            "lng": 128.593073,
            "title": "대구역 서측 지하주차장 인근 배달 이륜차 돌발 출몰 지역",
            "desc": "골목 코너 사각지대에서 오토바이가 급제동 없이 불쑥 튀어나올 수 있으니 방어운전 요망."
        }
    },
    {
        "id": 195,
        "prkplceNo": "PK-DAEGU-015",
        "prkplceNm": "대구역 남측 노상주차장",
        "latitude": 35.880572,
        "longitude": 128.591517,
        "prkcmprt": 150,
        "curParkCnt": 112,
        "difficulty": "중",
        "price_per_hour": 1500,
        "description": "최신식 입체 주차타워로 차량용 엘리베이터 진입 시 타이어를 정렬하여 정교하게 조작해야 하며 출구 경사가 높은 편입니다.",
        "tags": [
            "주차타워",
            "넓은 진입로",
            "높은 출구 경사"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.880208,
            "lng": 128.591683,
            "title": "대구역 남측 노상주차장 인근 일방통행 역주행 주의 지점",
            "desc": "착오로 일방통행로에 진입하려는 역주행 차량이 존재할 수 있으니 표지판을 엄수하십시오."
        }
    },
    {
        "id": 196,
        "prkplceNo": "PK-DAEGU-016",
        "prkplceNm": "대구역 북측 주차타워",
        "latitude": 35.879131,
        "longitude": 128.591181,
        "prkcmprt": 180,
        "curParkCnt": 144,
        "difficulty": "상",
        "price_per_hour": 2000,
        "description": "장애물이나 벽면 충돌 우려가 전혀 없는 넓은 야외 노외주차장으로 전면 및 후진 주차 실습에 최적의 요건을 제공합니다.",
        "tags": [
            "야외 노외",
            "초보 환영",
            "넓은 구획"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.878743,
            "lng": 128.591082,
            "title": "대구역 북측 주차타워 인근 광역 버스 환승 정체 교차로",
            "desc": "대형 노선 버스들의 우회전 궤적이 넓어 주행 차량을 위협할 수 있으니 안전거리를 넓게 확보하십시오."
        }
    },
    {
        "id": 197,
        "prkplceNo": "PK-DAEGU-017",
        "prkplceNm": "대구역 역전 공영주차장",
        "latitude": 35.877698,
        "longitude": 128.592022,
        "prkcmprt": 200,
        "curParkCnt": 170,
        "difficulty": "하",
        "price_per_hour": 2400,
        "description": "상가 밀집 지역에 위치하여 주말 및 야간에 극도로 혼잡하며, 지하 램프 나선 코너가 좁아 기둥 사각지대에 주의해야 합니다.",
        "tags": [
            "나선형 램프",
            "만차 대기",
            "좁은 기둥"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.877458,
            "lng": 128.591702,
            "title": "대구역 역전 공영주차장 인근 택시 승강구역 차선 엉킴 지점",
            "desc": "픽업 및 대기 택시들이 하위 차선을 점유하여 급차선 변경 차량이 다수 발생합니다."
        }
    },
    {
        "id": 198,
        "prkplceNo": "PK-DAEGU-018",
        "prkplceNm": "대구역 중앙 주차타워",
        "latitude": 35.877002,
        "longitude": 128.593807,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "중",
        "price_per_hour": 2500,
        "description": "지상 단층 평면 주차장으로 앞뒤 주차 폭에 충분한 여유 공간이 있어 초보자가 대형 SUV나 승용차를 대기 수월합니다.",
        "tags": [
            "지상 노외",
            "초보 적극추천",
            "장애물 없음"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.877016,
            "lng": 128.593407,
            "title": "대구역 중앙 주차타워 인근 전통시장 입구 보행자 무단횡단",
            "desc": "유모차 및 고령의 보행자분들이 수시로 도로를 건너므로 시야 확보 및 상시 정지 준비 필수."
        }
    },
    {
        "id": 199,
        "prkplceNo": "PK-DAEGU-019",
        "prkplceNm": "대구역 야외 임시주차장",
        "latitude": 35.877509,
        "longitude": 128.595796,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "상",
        "price_per_hour": 1500,
        "description": "비즈니스 오피스 연계 주차장으로 주중 출퇴근 시간대에 다소 혼잡하지만 주차 규격선이 뚜렷하고 동선이 잘 정리되어 있습니다.",
        "tags": [
            "오피스 밀집",
            "표준 규격선",
            "수월한 출입"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.877771,
            "lng": 128.595494,
            "title": "대구역 야외 임시주차장 인근 지하차도 진출입로 병목 구간",
            "desc": "지하차도에서 지상으로 고속 합류하는 차량들의 돌출이 잦으니 비상등 점멸 대기하십시오."
        }
    },
    {
        "id": 200,
        "prkplceNo": "PK-DAEGU-020",
        "prkplceNm": "대구역 골목 노상주차장",
        "latitude": 35.87915,
        "longitude": 128.597046,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "하",
        "price_per_hour": 2000,
        "description": "한적하고 조용한 공원 옆 야외 주차장으로 주말 산책객 방문 시간대를 제외하면 상시 여유롭고 안전한 주차가 가능합니다.",
        "tags": [
            "공원 주차장",
            "지상 노외",
            "초보 추천"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.879544,
            "lng": 128.596975,
            "title": "대구역 골목 노상주차장 인근 화물 탑차 조업 및 하역 정차",
            "desc": "택배 차량 및 화물차가 주차장 램프 출구를 침범 정차하므로 넓은 사각지대를 조심하세요."
        }
    },
    {
        "id": 201,
        "prkplceNo": "PK-DAEGU-021",
        "prkplceNm": "반월당 제1공영주차장",
        "latitude": 35.8654,
        "longitude": 128.5949,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "하",
        "price_per_hour": 1500,
        "description": "넓고 쾌적한 지상 주차 공간으로 입출차 통로폭이 넓고 장애물이 없어 초보 운전자분들이 가장 편하게 이용할 수 있습니다.",
        "tags": [
            "초보 추천",
            "지상 평지",
            "진입 수월"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.8658,
            "lng": 128.5949,
            "title": "반월당 제1공영주차장 인근 스쿨존 어린이 통행로",
            "desc": "등하교 시간 초등학생 통행량이 급증하므로 시속 20km 이하로 감속 운행하십시오."
        }
    },
    {
        "id": 202,
        "prkplceNo": "PK-DAEGU-022",
        "prkplceNm": "반월당 제2공영주차장",
        "latitude": 35.866341,
        "longitude": 128.594702,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "중",
        "price_per_hour": 2000,
        "description": "오피스 상업 밀집지역 빌딩 지하 주차장으로 주차 구획은 표준 규격이나 기둥 사각지대가 존재하므로 서행하십시오.",
        "tags": [
            "지하 주차",
            "기둥 인근 서행",
            "주중 혼잡"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.866652,
            "lng": 128.594953,
            "title": "반월당 제2공영주차장 인근 이면도로 불법 주정차 구역",
            "desc": "이면도로 양측에 불법 주정차가 심하여 양방향 교행이 불가능하니 양보 운전하십시오."
        }
    },
    {
        "id": 203,
        "prkplceNo": "PK-DAEGU-023",
        "prkplceNm": "반월당 동측 노외주차장",
        "latitude": 35.867061,
        "longitude": 128.593725,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "상",
        "price_per_hour": 2400,
        "description": "진출입로 회전 구간과 램프폭이 다소 협소한 주차 빌딩입니다. 입출차 시 휠 긁힘과 범퍼 접촉에 특별히 유의해 주시기 바랍니다.",
        "tags": [
            "램프 협소",
            "급커브 주의",
            "출퇴근 혼잡"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.867146,
            "lng": 128.594116,
            "title": "반월당 동측 노외주차장 인근 사거리 꼬리물기 상습 구간",
            "desc": "신호 변경 시 꼬리물기 차량 및 무리한 진입 차량이 잦아 추돌 우려가 큽니다."
        }
    },
    {
        "id": 204,
        "prkplceNo": "PK-DAEGU-024",
        "prkplceNm": "반월당 서측 지하주차장",
        "latitude": 35.867099,
        "longitude": 128.592315,
        "prkcmprt": 120,
        "curParkCnt": 84,
        "difficulty": "하",
        "price_per_hour": 2500,
        "description": "도로변에 평행으로 주차하는 노상 구역입니다. 주행 중인 뒤쪽 차량들의 흐름을 보며 안전하게 진입을 시도하셔야 합니다.",
        "tags": [
            "평행 주차",
            "도로변 노상",
            "대기 정체"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.86692,
            "lng": 128.592673,
            "title": "반월당 서측 지하주차장 인근 배달 이륜차 돌발 출몰 지역",
            "desc": "골목 코너 사각지대에서 오토바이가 급제동 없이 불쑥 튀어나올 수 있으니 방어운전 요망."
        }
    },
    {
        "id": 205,
        "prkplceNo": "PK-DAEGU-025",
        "prkplceNm": "반월당 남측 노상주차장",
        "latitude": 35.866272,
        "longitude": 128.591117,
        "prkcmprt": 150,
        "curParkCnt": 112,
        "difficulty": "중",
        "price_per_hour": 1500,
        "description": "최신식 입체 주차타워로 차량용 엘리베이터 진입 시 타이어를 정렬하여 정교하게 조작해야 하며 출구 경사가 높은 편입니다.",
        "tags": [
            "주차타워",
            "넓은 진입로",
            "높은 출구 경사"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.865908,
            "lng": 128.591283,
            "title": "반월당 남측 노상주차장 인근 일방통행 역주행 주의 지점",
            "desc": "착오로 일방통행로에 진입하려는 역주행 차량이 존재할 수 있으니 표지판을 엄수하십시오."
        }
    },
    {
        "id": 206,
        "prkplceNo": "PK-DAEGU-026",
        "prkplceNm": "반월당 북측 주차타워",
        "latitude": 35.864831,
        "longitude": 128.590781,
        "prkcmprt": 180,
        "curParkCnt": 144,
        "difficulty": "상",
        "price_per_hour": 2000,
        "description": "장애물이나 벽면 충돌 우려가 전혀 없는 넓은 야외 노외주차장으로 전면 및 후진 주차 실습에 최적의 요건을 제공합니다.",
        "tags": [
            "야외 노외",
            "초보 환영",
            "넓은 구획"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.864443,
            "lng": 128.590682,
            "title": "반월당 북측 주차타워 인근 광역 버스 환승 정체 교차로",
            "desc": "대형 노선 버스들의 우회전 궤적이 넓어 주행 차량을 위협할 수 있으니 안전거리를 넓게 확보하십시오."
        }
    },
    {
        "id": 207,
        "prkplceNo": "PK-DAEGU-027",
        "prkplceNm": "반월당 역전 공영주차장",
        "latitude": 35.863398,
        "longitude": 128.591622,
        "prkcmprt": 200,
        "curParkCnt": 170,
        "difficulty": "하",
        "price_per_hour": 2400,
        "description": "상가 밀집 지역에 위치하여 주말 및 야간에 극도로 혼잡하며, 지하 램프 나선 코너가 좁아 기둥 사각지대에 주의해야 합니다.",
        "tags": [
            "나선형 램프",
            "만차 대기",
            "좁은 기둥"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.863158,
            "lng": 128.591302,
            "title": "반월당 역전 공영주차장 인근 택시 승강구역 차선 엉킴 지점",
            "desc": "픽업 및 대기 택시들이 하위 차선을 점유하여 급차선 변경 차량이 다수 발생합니다."
        }
    },
    {
        "id": 208,
        "prkplceNo": "PK-DAEGU-028",
        "prkplceNm": "반월당 중앙 주차타워",
        "latitude": 35.862702,
        "longitude": 128.593407,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "중",
        "price_per_hour": 2500,
        "description": "지상 단층 평면 주차장으로 앞뒤 주차 폭에 충분한 여유 공간이 있어 초보자가 대형 SUV나 승용차를 대기 수월합니다.",
        "tags": [
            "지상 노외",
            "초보 적극추천",
            "장애물 없음"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.862716,
            "lng": 128.593007,
            "title": "반월당 중앙 주차타워 인근 전통시장 입구 보행자 무단횡단",
            "desc": "유모차 및 고령의 보행자분들이 수시로 도로를 건너므로 시야 확보 및 상시 정지 준비 필수."
        }
    },
    {
        "id": 209,
        "prkplceNo": "PK-DAEGU-029",
        "prkplceNm": "반월당 야외 임시주차장",
        "latitude": 35.863209,
        "longitude": 128.595396,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "상",
        "price_per_hour": 1500,
        "description": "비즈니스 오피스 연계 주차장으로 주중 출퇴근 시간대에 다소 혼잡하지만 주차 규격선이 뚜렷하고 동선이 잘 정리되어 있습니다.",
        "tags": [
            "오피스 밀집",
            "표준 규격선",
            "수월한 출입"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.863471,
            "lng": 128.595094,
            "title": "반월당 야외 임시주차장 인근 지하차도 진출입로 병목 구간",
            "desc": "지하차도에서 지상으로 고속 합류하는 차량들의 돌출이 잦으니 비상등 점멸 대기하십시오."
        }
    },
    {
        "id": 210,
        "prkplceNo": "PK-DAEGU-030",
        "prkplceNm": "반월당 골목 노상주차장",
        "latitude": 35.86485,
        "longitude": 128.596646,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "하",
        "price_per_hour": 2000,
        "description": "한적하고 조용한 공원 옆 야외 주차장으로 주말 산책객 방문 시간대를 제외하면 상시 여유롭고 안전한 주차가 가능합니다.",
        "tags": [
            "공원 주차장",
            "지상 노외",
            "초보 추천"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.865244,
            "lng": 128.596575,
            "title": "반월당 골목 노상주차장 인근 화물 탑차 조업 및 하역 정차",
            "desc": "택배 차량 및 화물차가 주차장 램프 출구를 침범 정차하므로 넓은 사각지대를 조심하세요."
        }
    },
    {
        "id": 211,
        "prkplceNo": "PK-DAEGU-031",
        "prkplceNm": "수성못 제1공영주차장",
        "latitude": 35.832,
        "longitude": 128.6166,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "하",
        "price_per_hour": 1500,
        "description": "넓고 쾌적한 지상 주차 공간으로 입출차 통로폭이 넓고 장애물이 없어 초보 운전자분들이 가장 편하게 이용할 수 있습니다.",
        "tags": [
            "초보 추천",
            "지상 평지",
            "진입 수월"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.8324,
            "lng": 128.6166,
            "title": "수성못 제1공영주차장 인근 스쿨존 어린이 통행로",
            "desc": "등하교 시간 초등학생 통행량이 급증하므로 시속 20km 이하로 감속 운행하십시오."
        }
    },
    {
        "id": 212,
        "prkplceNo": "PK-DAEGU-032",
        "prkplceNm": "수성못 제2공영주차장",
        "latitude": 35.832941,
        "longitude": 128.616402,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "중",
        "price_per_hour": 2000,
        "description": "오피스 상업 밀집지역 빌딩 지하 주차장으로 주차 구획은 표준 규격이나 기둥 사각지대가 존재하므로 서행하십시오.",
        "tags": [
            "지하 주차",
            "기둥 인근 서행",
            "주중 혼잡"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.833252,
            "lng": 128.616653,
            "title": "수성못 제2공영주차장 인근 이면도로 불법 주정차 구역",
            "desc": "이면도로 양측에 불법 주정차가 심하여 양방향 교행이 불가능하니 양보 운전하십시오."
        }
    },
    {
        "id": 213,
        "prkplceNo": "PK-DAEGU-033",
        "prkplceNm": "수성못 동측 노외주차장",
        "latitude": 35.833661,
        "longitude": 128.615425,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "상",
        "price_per_hour": 2400,
        "description": "진출입로 회전 구간과 램프폭이 다소 협소한 주차 빌딩입니다. 입출차 시 휠 긁힘과 범퍼 접촉에 특별히 유의해 주시기 바랍니다.",
        "tags": [
            "램프 협소",
            "급커브 주의",
            "출퇴근 혼잡"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.833746,
            "lng": 128.615816,
            "title": "수성못 동측 노외주차장 인근 사거리 꼬리물기 상습 구간",
            "desc": "신호 변경 시 꼬리물기 차량 및 무리한 진입 차량이 잦아 추돌 우려가 큽니다."
        }
    },
    {
        "id": 214,
        "prkplceNo": "PK-DAEGU-034",
        "prkplceNm": "수성못 서측 지하주차장",
        "latitude": 35.833699,
        "longitude": 128.614015,
        "prkcmprt": 120,
        "curParkCnt": 84,
        "difficulty": "하",
        "price_per_hour": 2500,
        "description": "도로변에 평행으로 주차하는 노상 구역입니다. 주행 중인 뒤쪽 차량들의 흐름을 보며 안전하게 진입을 시도하셔야 합니다.",
        "tags": [
            "평행 주차",
            "도로변 노상",
            "대기 정체"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.83352,
            "lng": 128.614373,
            "title": "수성못 서측 지하주차장 인근 배달 이륜차 돌발 출몰 지역",
            "desc": "골목 코너 사각지대에서 오토바이가 급제동 없이 불쑥 튀어나올 수 있으니 방어운전 요망."
        }
    },
    {
        "id": 215,
        "prkplceNo": "PK-DAEGU-035",
        "prkplceNm": "수성못 남측 노상주차장",
        "latitude": 35.832872,
        "longitude": 128.612817,
        "prkcmprt": 150,
        "curParkCnt": 112,
        "difficulty": "중",
        "price_per_hour": 1500,
        "description": "최신식 입체 주차타워로 차량용 엘리베이터 진입 시 타이어를 정렬하여 정교하게 조작해야 하며 출구 경사가 높은 편입니다.",
        "tags": [
            "주차타워",
            "넓은 진입로",
            "높은 출구 경사"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.832508,
            "lng": 128.612983,
            "title": "수성못 남측 노상주차장 인근 일방통행 역주행 주의 지점",
            "desc": "착오로 일방통행로에 진입하려는 역주행 차량이 존재할 수 있으니 표지판을 엄수하십시오."
        }
    },
    {
        "id": 216,
        "prkplceNo": "PK-DAEGU-036",
        "prkplceNm": "수성못 북측 주차타워",
        "latitude": 35.831431,
        "longitude": 128.612481,
        "prkcmprt": 180,
        "curParkCnt": 144,
        "difficulty": "상",
        "price_per_hour": 2000,
        "description": "장애물이나 벽면 충돌 우려가 전혀 없는 넓은 야외 노외주차장으로 전면 및 후진 주차 실습에 최적의 요건을 제공합니다.",
        "tags": [
            "야외 노외",
            "초보 환영",
            "넓은 구획"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.831043,
            "lng": 128.612382,
            "title": "수성못 북측 주차타워 인근 광역 버스 환승 정체 교차로",
            "desc": "대형 노선 버스들의 우회전 궤적이 넓어 주행 차량을 위협할 수 있으니 안전거리를 넓게 확보하십시오."
        }
    },
    {
        "id": 217,
        "prkplceNo": "PK-DAEGU-037",
        "prkplceNm": "수성못 역전 공영주차장",
        "latitude": 35.829998,
        "longitude": 128.613322,
        "prkcmprt": 200,
        "curParkCnt": 170,
        "difficulty": "하",
        "price_per_hour": 2400,
        "description": "상가 밀집 지역에 위치하여 주말 및 야간에 극도로 혼잡하며, 지하 램프 나선 코너가 좁아 기둥 사각지대에 주의해야 합니다.",
        "tags": [
            "나선형 램프",
            "만차 대기",
            "좁은 기둥"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.829758,
            "lng": 128.613002,
            "title": "수성못 역전 공영주차장 인근 택시 승강구역 차선 엉킴 지점",
            "desc": "픽업 및 대기 택시들이 하위 차선을 점유하여 급차선 변경 차량이 다수 발생합니다."
        }
    },
    {
        "id": 218,
        "prkplceNo": "PK-DAEGU-038",
        "prkplceNm": "수성못 중앙 주차타워",
        "latitude": 35.829302,
        "longitude": 128.615107,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "중",
        "price_per_hour": 2500,
        "description": "지상 단층 평면 주차장으로 앞뒤 주차 폭에 충분한 여유 공간이 있어 초보자가 대형 SUV나 승용차를 대기 수월합니다.",
        "tags": [
            "지상 노외",
            "초보 적극추천",
            "장애물 없음"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.829316,
            "lng": 128.614707,
            "title": "수성못 중앙 주차타워 인근 전통시장 입구 보행자 무단횡단",
            "desc": "유모차 및 고령의 보행자분들이 수시로 도로를 건너므로 시야 확보 및 상시 정지 준비 필수."
        }
    },
    {
        "id": 219,
        "prkplceNo": "PK-DAEGU-039",
        "prkplceNm": "수성못 야외 임시주차장",
        "latitude": 35.829809,
        "longitude": 128.617096,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "상",
        "price_per_hour": 1500,
        "description": "비즈니스 오피스 연계 주차장으로 주중 출퇴근 시간대에 다소 혼잡하지만 주차 규격선이 뚜렷하고 동선이 잘 정리되어 있습니다.",
        "tags": [
            "오피스 밀집",
            "표준 규격선",
            "수월한 출입"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.830071,
            "lng": 128.616794,
            "title": "수성못 야외 임시주차장 인근 지하차도 진출입로 병목 구간",
            "desc": "지하차도에서 지상으로 고속 합류하는 차량들의 돌출이 잦으니 비상등 점멸 대기하십시오."
        }
    },
    {
        "id": 220,
        "prkplceNo": "PK-DAEGU-040",
        "prkplceNm": "수성못 골목 노상주차장",
        "latitude": 35.83145,
        "longitude": 128.618346,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "하",
        "price_per_hour": 2000,
        "description": "한적하고 조용한 공원 옆 야외 주차장으로 주말 산책객 방문 시간대를 제외하면 상시 여유롭고 안전한 주차가 가능합니다.",
        "tags": [
            "공원 주차장",
            "지상 노외",
            "초보 추천"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.831844,
            "lng": 128.618275,
            "title": "수성못 골목 노상주차장 인근 화물 탑차 조업 및 하역 정차",
            "desc": "택배 차량 및 화물차가 주차장 램프 출구를 침범 정차하므로 넓은 사각지대를 조심하세요."
        }
    },
    {
        "id": 221,
        "prkplceNo": "PK-DAEGU-041",
        "prkplceNm": "경북대 정문 제1공영주차장",
        "latitude": 35.8905,
        "longitude": 128.6136,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "하",
        "price_per_hour": 1000,
        "description": "넓고 쾌적한 지상 주차 공간으로 입출차 통로폭이 넓고 장애물이 없어 초보 운전자분들이 가장 편하게 이용할 수 있습니다.",
        "tags": [
            "초보 추천",
            "지상 평지",
            "진입 수월"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.8909,
            "lng": 128.6136,
            "title": "경북대 정문 제1공영주차장 인근 스쿨존 어린이 통행로",
            "desc": "등하교 시간 초등학생 통행량이 급증하므로 시속 20km 이하로 감속 운행하십시오."
        }
    },
    {
        "id": 222,
        "prkplceNo": "PK-DAEGU-042",
        "prkplceNm": "경북대 정문 제2공영주차장",
        "latitude": 35.891441,
        "longitude": 128.613402,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "중",
        "price_per_hour": 1000,
        "description": "오피스 상업 밀집지역 빌딩 지하 주차장으로 주차 구획은 표준 규격이나 기둥 사각지대가 존재하므로 서행하십시오.",
        "tags": [
            "지하 주차",
            "기둥 인근 서행",
            "주중 혼잡"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.891752,
            "lng": 128.613653,
            "title": "경북대 정문 제2공영주차장 인근 이면도로 불법 주정차 구역",
            "desc": "이면도로 양측에 불법 주정차가 심하여 양방향 교행이 불가능하니 양보 운전하십시오."
        }
    },
    {
        "id": 223,
        "prkplceNo": "PK-DAEGU-043",
        "prkplceNm": "경북대 정문 동측 노외주차장",
        "latitude": 35.892161,
        "longitude": 128.612425,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "상",
        "price_per_hour": 1000,
        "description": "진출입로 회전 구간과 램프폭이 다소 협소한 주차 빌딩입니다. 입출차 시 휠 긁힘과 범퍼 접촉에 특별히 유의해 주시기 바랍니다.",
        "tags": [
            "램프 협소",
            "급커브 주의",
            "출퇴근 혼잡"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.892246,
            "lng": 128.612816,
            "title": "경북대 정문 동측 노외주차장 인근 사거리 꼬리물기 상습 구간",
            "desc": "신호 변경 시 꼬리물기 차량 및 무리한 진입 차량이 잦아 추돌 우려가 큽니다."
        }
    },
    {
        "id": 224,
        "prkplceNo": "PK-DAEGU-044",
        "prkplceNm": "경북대 정문 서측 지하주차장",
        "latitude": 35.892199,
        "longitude": 128.611015,
        "prkcmprt": 120,
        "curParkCnt": 84,
        "difficulty": "하",
        "price_per_hour": 1000,
        "description": "도로변에 평행으로 주차하는 노상 구역입니다. 주행 중인 뒤쪽 차량들의 흐름을 보며 안전하게 진입을 시도하셔야 합니다.",
        "tags": [
            "평행 주차",
            "도로변 노상",
            "대기 정체"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.89202,
            "lng": 128.611373,
            "title": "경북대 정문 서측 지하주차장 인근 배달 이륜차 돌발 출몰 지역",
            "desc": "골목 코너 사각지대에서 오토바이가 급제동 없이 불쑥 튀어나올 수 있으니 방어운전 요망."
        }
    },
    {
        "id": 225,
        "prkplceNo": "PK-DAEGU-045",
        "prkplceNm": "경북대 정문 남측 노상주차장",
        "latitude": 35.891372,
        "longitude": 128.609817,
        "prkcmprt": 150,
        "curParkCnt": 112,
        "difficulty": "중",
        "price_per_hour": 1000,
        "description": "최신식 입체 주차타워로 차량용 엘리베이터 진입 시 타이어를 정렬하여 정교하게 조작해야 하며 출구 경사가 높은 편입니다.",
        "tags": [
            "주차타워",
            "넓은 진입로",
            "높은 출구 경사"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.891008,
            "lng": 128.609983,
            "title": "경북대 정문 남측 노상주차장 인근 일방통행 역주행 주의 지점",
            "desc": "착오로 일방통행로에 진입하려는 역주행 차량이 존재할 수 있으니 표지판을 엄수하십시오."
        }
    },
    {
        "id": 226,
        "prkplceNo": "PK-DAEGU-046",
        "prkplceNm": "경북대 정문 북측 주차타워",
        "latitude": 35.889931,
        "longitude": 128.609481,
        "prkcmprt": 180,
        "curParkCnt": 144,
        "difficulty": "상",
        "price_per_hour": 1000,
        "description": "장애물이나 벽면 충돌 우려가 전혀 없는 넓은 야외 노외주차장으로 전면 및 후진 주차 실습에 최적의 요건을 제공합니다.",
        "tags": [
            "야외 노외",
            "초보 환영",
            "넓은 구획"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.889543,
            "lng": 128.609382,
            "title": "경북대 정문 북측 주차타워 인근 광역 버스 환승 정체 교차로",
            "desc": "대형 노선 버스들의 우회전 궤적이 넓어 주행 차량을 위협할 수 있으니 안전거리를 넓게 확보하십시오."
        }
    },
    {
        "id": 227,
        "prkplceNo": "PK-DAEGU-047",
        "prkplceNm": "경북대 정문 역전 공영주차장",
        "latitude": 35.888498,
        "longitude": 128.610322,
        "prkcmprt": 200,
        "curParkCnt": 170,
        "difficulty": "하",
        "price_per_hour": 1000,
        "description": "상가 밀집 지역에 위치하여 주말 및 야간에 극도로 혼잡하며, 지하 램프 나선 코너가 좁아 기둥 사각지대에 주의해야 합니다.",
        "tags": [
            "나선형 램프",
            "만차 대기",
            "좁은 기둥"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.888258,
            "lng": 128.610002,
            "title": "경북대 정문 역전 공영주차장 인근 택시 승강구역 차선 엉킴 지점",
            "desc": "픽업 및 대기 택시들이 하위 차선을 점유하여 급차선 변경 차량이 다수 발생합니다."
        }
    },
    {
        "id": 228,
        "prkplceNo": "PK-DAEGU-048",
        "prkplceNm": "경북대 정문 중앙 주차타워",
        "latitude": 35.887802,
        "longitude": 128.612107,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "중",
        "price_per_hour": 1000,
        "description": "지상 단층 평면 주차장으로 앞뒤 주차 폭에 충분한 여유 공간이 있어 초보자가 대형 SUV나 승용차를 대기 수월합니다.",
        "tags": [
            "지상 노외",
            "초보 적극추천",
            "장애물 없음"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.887816,
            "lng": 128.611707,
            "title": "경북대 정문 중앙 주차타워 인근 전통시장 입구 보행자 무단횡단",
            "desc": "유모차 및 고령의 보행자분들이 수시로 도로를 건너므로 시야 확보 및 상시 정지 준비 필수."
        }
    },
    {
        "id": 229,
        "prkplceNo": "PK-DAEGU-049",
        "prkplceNm": "경북대 정문 야외 임시주차장",
        "latitude": 35.888309,
        "longitude": 128.614096,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "상",
        "price_per_hour": 1000,
        "description": "비즈니스 오피스 연계 주차장으로 주중 출퇴근 시간대에 다소 혼잡하지만 주차 규격선이 뚜렷하고 동선이 잘 정리되어 있습니다.",
        "tags": [
            "오피스 밀집",
            "표준 규격선",
            "수월한 출입"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.888571,
            "lng": 128.613794,
            "title": "경북대 정문 야외 임시주차장 인근 지하차도 진출입로 병목 구간",
            "desc": "지하차도에서 지상으로 고속 합류하는 차량들의 돌출이 잦으니 비상등 점멸 대기하십시오."
        }
    },
    {
        "id": 230,
        "prkplceNo": "PK-DAEGU-050",
        "prkplceNm": "경북대 정문 골목 노상주차장",
        "latitude": 35.88995,
        "longitude": 128.615346,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "하",
        "price_per_hour": 1000,
        "description": "한적하고 조용한 공원 옆 야외 주차장으로 주말 산책객 방문 시간대를 제외하면 상시 여유롭고 안전한 주차가 가능합니다.",
        "tags": [
            "공원 주차장",
            "지상 노외",
            "초보 추천"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.890344,
            "lng": 128.615275,
            "title": "경북대 정문 골목 노상주차장 인근 화물 탑차 조업 및 하역 정차",
            "desc": "택배 차량 및 화물차가 주차장 램프 출구를 침범 정차하므로 넓은 사각지대를 조심하세요."
        }
    },
    {
        "id": 231,
        "prkplceNo": "PK-DAEGU-051",
        "prkplceNm": "동대구역 제1공영주차장",
        "latitude": 35.877,
        "longitude": 128.6301,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "하",
        "price_per_hour": 1500,
        "description": "넓고 쾌적한 지상 주차 공간으로 입출차 통로폭이 넓고 장애물이 없어 초보 운전자분들이 가장 편하게 이용할 수 있습니다.",
        "tags": [
            "초보 추천",
            "지상 평지",
            "진입 수월"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.8774,
            "lng": 128.6301,
            "title": "동대구역 제1공영주차장 인근 스쿨존 어린이 통행로",
            "desc": "등하교 시간 초등학생 통행량이 급증하므로 시속 20km 이하로 감속 운행하십시오."
        }
    },
    {
        "id": 232,
        "prkplceNo": "PK-DAEGU-052",
        "prkplceNm": "동대구역 제2공영주차장",
        "latitude": 35.877941,
        "longitude": 128.629902,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "중",
        "price_per_hour": 2000,
        "description": "오피스 상업 밀집지역 빌딩 지하 주차장으로 주차 구획은 표준 규격이나 기둥 사각지대가 존재하므로 서행하십시오.",
        "tags": [
            "지하 주차",
            "기둥 인근 서행",
            "주중 혼잡"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.878252,
            "lng": 128.630153,
            "title": "동대구역 제2공영주차장 인근 이면도로 불법 주정차 구역",
            "desc": "이면도로 양측에 불법 주정차가 심하여 양방향 교행이 불가능하니 양보 운전하십시오."
        }
    },
    {
        "id": 233,
        "prkplceNo": "PK-DAEGU-053",
        "prkplceNm": "동대구역 동측 노외주차장",
        "latitude": 35.878661,
        "longitude": 128.628925,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "상",
        "price_per_hour": 2400,
        "description": "진출입로 회전 구간과 램프폭이 다소 협소한 주차 빌딩입니다. 입출차 시 휠 긁힘과 범퍼 접촉에 특별히 유의해 주시기 바랍니다.",
        "tags": [
            "램프 협소",
            "급커브 주의",
            "출퇴근 혼잡"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.878746,
            "lng": 128.629316,
            "title": "동대구역 동측 노외주차장 인근 사거리 꼬리물기 상습 구간",
            "desc": "신호 변경 시 꼬리물기 차량 및 무리한 진입 차량이 잦아 추돌 우려가 큽니다."
        }
    },
    {
        "id": 234,
        "prkplceNo": "PK-DAEGU-054",
        "prkplceNm": "동대구역 서측 지하주차장",
        "latitude": 35.878699,
        "longitude": 128.627515,
        "prkcmprt": 120,
        "curParkCnt": 84,
        "difficulty": "하",
        "price_per_hour": 2500,
        "description": "도로변에 평행으로 주차하는 노상 구역입니다. 주행 중인 뒤쪽 차량들의 흐름을 보며 안전하게 진입을 시도하셔야 합니다.",
        "tags": [
            "평행 주차",
            "도로변 노상",
            "대기 정체"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.87852,
            "lng": 128.627873,
            "title": "동대구역 서측 지하주차장 인근 배달 이륜차 돌발 출몰 지역",
            "desc": "골목 코너 사각지대에서 오토바이가 급제동 없이 불쑥 튀어나올 수 있으니 방어운전 요망."
        }
    },
    {
        "id": 235,
        "prkplceNo": "PK-DAEGU-055",
        "prkplceNm": "동대구역 남측 노상주차장",
        "latitude": 35.877872,
        "longitude": 128.626317,
        "prkcmprt": 150,
        "curParkCnt": 112,
        "difficulty": "중",
        "price_per_hour": 1500,
        "description": "최신식 입체 주차타워로 차량용 엘리베이터 진입 시 타이어를 정렬하여 정교하게 조작해야 하며 출구 경사가 높은 편입니다.",
        "tags": [
            "주차타워",
            "넓은 진입로",
            "높은 출구 경사"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.877508,
            "lng": 128.626483,
            "title": "동대구역 남측 노상주차장 인근 일방통행 역주행 주의 지점",
            "desc": "착오로 일방통행로에 진입하려는 역주행 차량이 존재할 수 있으니 표지판을 엄수하십시오."
        }
    },
    {
        "id": 236,
        "prkplceNo": "PK-DAEGU-056",
        "prkplceNm": "동대구역 북측 주차타워",
        "latitude": 35.876431,
        "longitude": 128.625981,
        "prkcmprt": 180,
        "curParkCnt": 144,
        "difficulty": "상",
        "price_per_hour": 2000,
        "description": "장애물이나 벽면 충돌 우려가 전혀 없는 넓은 야외 노외주차장으로 전면 및 후진 주차 실습에 최적의 요건을 제공합니다.",
        "tags": [
            "야외 노외",
            "초보 환영",
            "넓은 구획"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.876043,
            "lng": 128.625882,
            "title": "동대구역 북측 주차타워 인근 광역 버스 환승 정체 교차로",
            "desc": "대형 노선 버스들의 우회전 궤적이 넓어 주행 차량을 위협할 수 있으니 안전거리를 넓게 확보하십시오."
        }
    },
    {
        "id": 237,
        "prkplceNo": "PK-DAEGU-057",
        "prkplceNm": "동대구역 역전 공영주차장",
        "latitude": 35.874998,
        "longitude": 128.626822,
        "prkcmprt": 200,
        "curParkCnt": 170,
        "difficulty": "하",
        "price_per_hour": 2400,
        "description": "상가 밀집 지역에 위치하여 주말 및 야간에 극도로 혼잡하며, 지하 램프 나선 코너가 좁아 기둥 사각지대에 주의해야 합니다.",
        "tags": [
            "나선형 램프",
            "만차 대기",
            "좁은 기둥"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.874758,
            "lng": 128.626502,
            "title": "동대구역 역전 공영주차장 인근 택시 승강구역 차선 엉킴 지점",
            "desc": "픽업 및 대기 택시들이 하위 차선을 점유하여 급차선 변경 차량이 다수 발생합니다."
        }
    },
    {
        "id": 238,
        "prkplceNo": "PK-DAEGU-058",
        "prkplceNm": "동대구역 중앙 주차타워",
        "latitude": 35.874302,
        "longitude": 128.628607,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "중",
        "price_per_hour": 2500,
        "description": "지상 단층 평면 주차장으로 앞뒤 주차 폭에 충분한 여유 공간이 있어 초보자가 대형 SUV나 승용차를 대기 수월합니다.",
        "tags": [
            "지상 노외",
            "초보 적극추천",
            "장애물 없음"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.874316,
            "lng": 128.628207,
            "title": "동대구역 중앙 주차타워 인근 전통시장 입구 보행자 무단횡단",
            "desc": "유모차 및 고령의 보행자분들이 수시로 도로를 건너므로 시야 확보 및 상시 정지 준비 필수."
        }
    },
    {
        "id": 239,
        "prkplceNo": "PK-DAEGU-059",
        "prkplceNm": "동대구역 야외 임시주차장",
        "latitude": 35.874809,
        "longitude": 128.630596,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "상",
        "price_per_hour": 1500,
        "description": "비즈니스 오피스 연계 주차장으로 주중 출퇴근 시간대에 다소 혼잡하지만 주차 규격선이 뚜렷하고 동선이 잘 정리되어 있습니다.",
        "tags": [
            "오피스 밀집",
            "표준 규격선",
            "수월한 출입"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.875071,
            "lng": 128.630294,
            "title": "동대구역 야외 임시주차장 인근 지하차도 진출입로 병목 구간",
            "desc": "지하차도에서 지상으로 고속 합류하는 차량들의 돌출이 잦으니 비상등 점멸 대기하십시오."
        }
    },
    {
        "id": 240,
        "prkplceNo": "PK-DAEGU-060",
        "prkplceNm": "동대구역 골목 노상주차장",
        "latitude": 35.87645,
        "longitude": 128.631846,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "하",
        "price_per_hour": 2000,
        "description": "한적하고 조용한 공원 옆 야외 주차장으로 주말 산책객 방문 시간대를 제외하면 상시 여유롭고 안전한 주차가 가능합니다.",
        "tags": [
            "공원 주차장",
            "지상 노외",
            "초보 추천"
        ],
        "region": "대구",
        "dangerZone": {
            "lat": 35.876844,
            "lng": 128.631775,
            "title": "동대구역 골목 노상주차장 인근 화물 탑차 조업 및 하역 정차",
            "desc": "택배 차량 및 화물차가 주차장 램프 출구를 침범 정차하므로 넓은 사각지대를 조심하세요."
        }
    },
    {
        "id": 241,
        "prkplceNo": "PK-GWANGJU-001",
        "prkplceNm": "충장로 제1공영주차장",
        "latitude": 35.1481,
        "longitude": 126.9205,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "하",
        "price_per_hour": 1000,
        "description": "넓고 쾌적한 지상 주차 공간으로 입출차 통로폭이 넓고 장애물이 없어 초보 운전자분들이 가장 편하게 이용할 수 있습니다.",
        "tags": [
            "초보 추천",
            "지상 평지",
            "진입 수월"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.1485,
            "lng": 126.9205,
            "title": "충장로 제1공영주차장 인근 스쿨존 어린이 통행로",
            "desc": "등하교 시간 초등학생 통행량이 급증하므로 시속 20km 이하로 감속 운행하십시오."
        }
    },
    {
        "id": 242,
        "prkplceNo": "PK-GWANGJU-002",
        "prkplceNm": "충장로 제2공영주차장",
        "latitude": 35.149041,
        "longitude": 126.920302,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "중",
        "price_per_hour": 1200,
        "description": "오피스 상업 밀집지역 빌딩 지하 주차장으로 주차 구획은 표준 규격이나 기둥 사각지대가 존재하므로 서행하십시오.",
        "tags": [
            "지하 주차",
            "기둥 인근 서행",
            "주중 혼잡"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.149352,
            "lng": 126.920553,
            "title": "충장로 제2공영주차장 인근 이면도로 불법 주정차 구역",
            "desc": "이면도로 양측에 불법 주정차가 심하여 양방향 교행이 불가능하니 양보 운전하십시오."
        }
    },
    {
        "id": 243,
        "prkplceNo": "PK-GWANGJU-003",
        "prkplceNm": "충장로 동측 노외주차장",
        "latitude": 35.149761,
        "longitude": 126.919325,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "상",
        "price_per_hour": 1500,
        "description": "진출입로 회전 구간과 램프폭이 다소 협소한 주차 빌딩입니다. 입출차 시 휠 긁힘과 범퍼 접촉에 특별히 유의해 주시기 바랍니다.",
        "tags": [
            "램프 협소",
            "급커브 주의",
            "출퇴근 혼잡"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.149846,
            "lng": 126.919716,
            "title": "충장로 동측 노외주차장 인근 사거리 꼬리물기 상습 구간",
            "desc": "신호 변경 시 꼬리물기 차량 및 무리한 진입 차량이 잦아 추돌 우려가 큽니다."
        }
    },
    {
        "id": 244,
        "prkplceNo": "PK-GWANGJU-004",
        "prkplceNm": "충장로 서측 지하주차장",
        "latitude": 35.149799,
        "longitude": 126.917915,
        "prkcmprt": 120,
        "curParkCnt": 84,
        "difficulty": "하",
        "price_per_hour": 2000,
        "description": "도로변에 평행으로 주차하는 노상 구역입니다. 주행 중인 뒤쪽 차량들의 흐름을 보며 안전하게 진입을 시도하셔야 합니다.",
        "tags": [
            "평행 주차",
            "도로변 노상",
            "대기 정체"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.14962,
            "lng": 126.918273,
            "title": "충장로 서측 지하주차장 인근 배달 이륜차 돌발 출몰 지역",
            "desc": "골목 코너 사각지대에서 오토바이가 급제동 없이 불쑥 튀어나올 수 있으니 방어운전 요망."
        }
    },
    {
        "id": 245,
        "prkplceNo": "PK-GWANGJU-005",
        "prkplceNm": "충장로 남측 노상주차장",
        "latitude": 35.148972,
        "longitude": 126.916717,
        "prkcmprt": 150,
        "curParkCnt": 112,
        "difficulty": "중",
        "price_per_hour": 1000,
        "description": "최신식 입체 주차타워로 차량용 엘리베이터 진입 시 타이어를 정렬하여 정교하게 조작해야 하며 출구 경사가 높은 편입니다.",
        "tags": [
            "주차타워",
            "넓은 진입로",
            "높은 출구 경사"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.148608,
            "lng": 126.916883,
            "title": "충장로 남측 노상주차장 인근 일방통행 역주행 주의 지점",
            "desc": "착오로 일방통행로에 진입하려는 역주행 차량이 존재할 수 있으니 표지판을 엄수하십시오."
        }
    },
    {
        "id": 246,
        "prkplceNo": "PK-GWANGJU-006",
        "prkplceNm": "충장로 북측 주차타워",
        "latitude": 35.147531,
        "longitude": 126.916381,
        "prkcmprt": 180,
        "curParkCnt": 144,
        "difficulty": "상",
        "price_per_hour": 1200,
        "description": "장애물이나 벽면 충돌 우려가 전혀 없는 넓은 야외 노외주차장으로 전면 및 후진 주차 실습에 최적의 요건을 제공합니다.",
        "tags": [
            "야외 노외",
            "초보 환영",
            "넓은 구획"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.147143,
            "lng": 126.916282,
            "title": "충장로 북측 주차타워 인근 광역 버스 환승 정체 교차로",
            "desc": "대형 노선 버스들의 우회전 궤적이 넓어 주행 차량을 위협할 수 있으니 안전거리를 넓게 확보하십시오."
        }
    },
    {
        "id": 247,
        "prkplceNo": "PK-GWANGJU-007",
        "prkplceNm": "충장로 역전 공영주차장",
        "latitude": 35.146098,
        "longitude": 126.917222,
        "prkcmprt": 200,
        "curParkCnt": 170,
        "difficulty": "하",
        "price_per_hour": 1500,
        "description": "상가 밀집 지역에 위치하여 주말 및 야간에 극도로 혼잡하며, 지하 램프 나선 코너가 좁아 기둥 사각지대에 주의해야 합니다.",
        "tags": [
            "나선형 램프",
            "만차 대기",
            "좁은 기둥"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.145858,
            "lng": 126.916902,
            "title": "충장로 역전 공영주차장 인근 택시 승강구역 차선 엉킴 지점",
            "desc": "픽업 및 대기 택시들이 하위 차선을 점유하여 급차선 변경 차량이 다수 발생합니다."
        }
    },
    {
        "id": 248,
        "prkplceNo": "PK-GWANGJU-008",
        "prkplceNm": "충장로 중앙 주차타워",
        "latitude": 35.145402,
        "longitude": 126.919007,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "중",
        "price_per_hour": 2000,
        "description": "지상 단층 평면 주차장으로 앞뒤 주차 폭에 충분한 여유 공간이 있어 초보자가 대형 SUV나 승용차를 대기 수월합니다.",
        "tags": [
            "지상 노외",
            "초보 적극추천",
            "장애물 없음"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.145416,
            "lng": 126.918607,
            "title": "충장로 중앙 주차타워 인근 전통시장 입구 보행자 무단횡단",
            "desc": "유모차 및 고령의 보행자분들이 수시로 도로를 건너므로 시야 확보 및 상시 정지 준비 필수."
        }
    },
    {
        "id": 249,
        "prkplceNo": "PK-GWANGJU-009",
        "prkplceNm": "충장로 야외 임시주차장",
        "latitude": 35.145909,
        "longitude": 126.920996,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "상",
        "price_per_hour": 1000,
        "description": "비즈니스 오피스 연계 주차장으로 주중 출퇴근 시간대에 다소 혼잡하지만 주차 규격선이 뚜렷하고 동선이 잘 정리되어 있습니다.",
        "tags": [
            "오피스 밀집",
            "표준 규격선",
            "수월한 출입"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.146171,
            "lng": 126.920694,
            "title": "충장로 야외 임시주차장 인근 지하차도 진출입로 병목 구간",
            "desc": "지하차도에서 지상으로 고속 합류하는 차량들의 돌출이 잦으니 비상등 점멸 대기하십시오."
        }
    },
    {
        "id": 250,
        "prkplceNo": "PK-GWANGJU-010",
        "prkplceNm": "충장로 골목 노상주차장",
        "latitude": 35.14755,
        "longitude": 126.922246,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "하",
        "price_per_hour": 1200,
        "description": "한적하고 조용한 공원 옆 야외 주차장으로 주말 산책객 방문 시간대를 제외하면 상시 여유롭고 안전한 주차가 가능합니다.",
        "tags": [
            "공원 주차장",
            "지상 노외",
            "초보 추천"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.147944,
            "lng": 126.922175,
            "title": "충장로 골목 노상주차장 인근 화물 탑차 조업 및 하역 정차",
            "desc": "택배 차량 및 화물차가 주차장 램프 출구를 침범 정차하므로 넓은 사각지대를 조심하세요."
        }
    },
    {
        "id": 251,
        "prkplceNo": "PK-GWANGJU-011",
        "prkplceNm": "광주송정역 제1공영주차장",
        "latitude": 35.1378,
        "longitude": 126.7925,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "하",
        "price_per_hour": 1000,
        "description": "넓고 쾌적한 지상 주차 공간으로 입출차 통로폭이 넓고 장애물이 없어 초보 운전자분들이 가장 편하게 이용할 수 있습니다.",
        "tags": [
            "초보 추천",
            "지상 평지",
            "진입 수월"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.1382,
            "lng": 126.7925,
            "title": "광주송정역 제1공영주차장 인근 스쿨존 어린이 통행로",
            "desc": "등하교 시간 초등학생 통행량이 급증하므로 시속 20km 이하로 감속 운행하십시오."
        }
    },
    {
        "id": 252,
        "prkplceNo": "PK-GWANGJU-012",
        "prkplceNm": "광주송정역 제2공영주차장",
        "latitude": 35.138741,
        "longitude": 126.792302,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "중",
        "price_per_hour": 1200,
        "description": "오피스 상업 밀집지역 빌딩 지하 주차장으로 주차 구획은 표준 규격이나 기둥 사각지대가 존재하므로 서행하십시오.",
        "tags": [
            "지하 주차",
            "기둥 인근 서행",
            "주중 혼잡"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.139052,
            "lng": 126.792553,
            "title": "광주송정역 제2공영주차장 인근 이면도로 불법 주정차 구역",
            "desc": "이면도로 양측에 불법 주정차가 심하여 양방향 교행이 불가능하니 양보 운전하십시오."
        }
    },
    {
        "id": 253,
        "prkplceNo": "PK-GWANGJU-013",
        "prkplceNm": "광주송정역 동측 노외주차장",
        "latitude": 35.139461,
        "longitude": 126.791325,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "상",
        "price_per_hour": 1500,
        "description": "진출입로 회전 구간과 램프폭이 다소 협소한 주차 빌딩입니다. 입출차 시 휠 긁힘과 범퍼 접촉에 특별히 유의해 주시기 바랍니다.",
        "tags": [
            "램프 협소",
            "급커브 주의",
            "출퇴근 혼잡"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.139546,
            "lng": 126.791716,
            "title": "광주송정역 동측 노외주차장 인근 사거리 꼬리물기 상습 구간",
            "desc": "신호 변경 시 꼬리물기 차량 및 무리한 진입 차량이 잦아 추돌 우려가 큽니다."
        }
    },
    {
        "id": 254,
        "prkplceNo": "PK-GWANGJU-014",
        "prkplceNm": "광주송정역 서측 지하주차장",
        "latitude": 35.139499,
        "longitude": 126.789915,
        "prkcmprt": 120,
        "curParkCnt": 84,
        "difficulty": "하",
        "price_per_hour": 2000,
        "description": "도로변에 평행으로 주차하는 노상 구역입니다. 주행 중인 뒤쪽 차량들의 흐름을 보며 안전하게 진입을 시도하셔야 합니다.",
        "tags": [
            "평행 주차",
            "도로변 노상",
            "대기 정체"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.13932,
            "lng": 126.790273,
            "title": "광주송정역 서측 지하주차장 인근 배달 이륜차 돌발 출몰 지역",
            "desc": "골목 코너 사각지대에서 오토바이가 급제동 없이 불쑥 튀어나올 수 있으니 방어운전 요망."
        }
    },
    {
        "id": 255,
        "prkplceNo": "PK-GWANGJU-015",
        "prkplceNm": "광주송정역 남측 노상주차장",
        "latitude": 35.138672,
        "longitude": 126.788717,
        "prkcmprt": 150,
        "curParkCnt": 112,
        "difficulty": "중",
        "price_per_hour": 1000,
        "description": "최신식 입체 주차타워로 차량용 엘리베이터 진입 시 타이어를 정렬하여 정교하게 조작해야 하며 출구 경사가 높은 편입니다.",
        "tags": [
            "주차타워",
            "넓은 진입로",
            "높은 출구 경사"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.138308,
            "lng": 126.788883,
            "title": "광주송정역 남측 노상주차장 인근 일방통행 역주행 주의 지점",
            "desc": "착오로 일방통행로에 진입하려는 역주행 차량이 존재할 수 있으니 표지판을 엄수하십시오."
        }
    },
    {
        "id": 256,
        "prkplceNo": "PK-GWANGJU-016",
        "prkplceNm": "광주송정역 북측 주차타워",
        "latitude": 35.137231,
        "longitude": 126.788381,
        "prkcmprt": 180,
        "curParkCnt": 144,
        "difficulty": "상",
        "price_per_hour": 1200,
        "description": "장애물이나 벽면 충돌 우려가 전혀 없는 넓은 야외 노외주차장으로 전면 및 후진 주차 실습에 최적의 요건을 제공합니다.",
        "tags": [
            "야외 노외",
            "초보 환영",
            "넓은 구획"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.136843,
            "lng": 126.788282,
            "title": "광주송정역 북측 주차타워 인근 광역 버스 환승 정체 교차로",
            "desc": "대형 노선 버스들의 우회전 궤적이 넓어 주행 차량을 위협할 수 있으니 안전거리를 넓게 확보하십시오."
        }
    },
    {
        "id": 257,
        "prkplceNo": "PK-GWANGJU-017",
        "prkplceNm": "광주송정역 역전 공영주차장",
        "latitude": 35.135798,
        "longitude": 126.789222,
        "prkcmprt": 200,
        "curParkCnt": 170,
        "difficulty": "하",
        "price_per_hour": 1500,
        "description": "상가 밀집 지역에 위치하여 주말 및 야간에 극도로 혼잡하며, 지하 램프 나선 코너가 좁아 기둥 사각지대에 주의해야 합니다.",
        "tags": [
            "나선형 램프",
            "만차 대기",
            "좁은 기둥"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.135558,
            "lng": 126.788902,
            "title": "광주송정역 역전 공영주차장 인근 택시 승강구역 차선 엉킴 지점",
            "desc": "픽업 및 대기 택시들이 하위 차선을 점유하여 급차선 변경 차량이 다수 발생합니다."
        }
    },
    {
        "id": 258,
        "prkplceNo": "PK-GWANGJU-018",
        "prkplceNm": "광주송정역 중앙 주차타워",
        "latitude": 35.135102,
        "longitude": 126.791007,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "중",
        "price_per_hour": 2000,
        "description": "지상 단층 평면 주차장으로 앞뒤 주차 폭에 충분한 여유 공간이 있어 초보자가 대형 SUV나 승용차를 대기 수월합니다.",
        "tags": [
            "지상 노외",
            "초보 적극추천",
            "장애물 없음"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.135116,
            "lng": 126.790607,
            "title": "광주송정역 중앙 주차타워 인근 전통시장 입구 보행자 무단횡단",
            "desc": "유모차 및 고령의 보행자분들이 수시로 도로를 건너므로 시야 확보 및 상시 정지 준비 필수."
        }
    },
    {
        "id": 259,
        "prkplceNo": "PK-GWANGJU-019",
        "prkplceNm": "광주송정역 야외 임시주차장",
        "latitude": 35.135609,
        "longitude": 126.792996,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "상",
        "price_per_hour": 1000,
        "description": "비즈니스 오피스 연계 주차장으로 주중 출퇴근 시간대에 다소 혼잡하지만 주차 규격선이 뚜렷하고 동선이 잘 정리되어 있습니다.",
        "tags": [
            "오피스 밀집",
            "표준 규격선",
            "수월한 출입"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.135871,
            "lng": 126.792694,
            "title": "광주송정역 야외 임시주차장 인근 지하차도 진출입로 병목 구간",
            "desc": "지하차도에서 지상으로 고속 합류하는 차량들의 돌출이 잦으니 비상등 점멸 대기하십시오."
        }
    },
    {
        "id": 260,
        "prkplceNo": "PK-GWANGJU-020",
        "prkplceNm": "광주송정역 골목 노상주차장",
        "latitude": 35.13725,
        "longitude": 126.794246,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "하",
        "price_per_hour": 1200,
        "description": "한적하고 조용한 공원 옆 야외 주차장으로 주말 산책객 방문 시간대를 제외하면 상시 여유롭고 안전한 주차가 가능합니다.",
        "tags": [
            "공원 주차장",
            "지상 노외",
            "초보 추천"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.137644,
            "lng": 126.794175,
            "title": "광주송정역 골목 노상주차장 인근 화물 탑차 조업 및 하역 정차",
            "desc": "택배 차량 및 화물차가 주차장 램프 출구를 침범 정차하므로 넓은 사각지대를 조심하세요."
        }
    },
    {
        "id": 261,
        "prkplceNo": "PK-GWANGJU-021",
        "prkplceNm": "광주역 제1공영주차장",
        "latitude": 35.1654,
        "longitude": 126.9108,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "하",
        "price_per_hour": 1000,
        "description": "넓고 쾌적한 지상 주차 공간으로 입출차 통로폭이 넓고 장애물이 없어 초보 운전자분들이 가장 편하게 이용할 수 있습니다.",
        "tags": [
            "초보 추천",
            "지상 평지",
            "진입 수월"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.1658,
            "lng": 126.9108,
            "title": "광주역 제1공영주차장 인근 스쿨존 어린이 통행로",
            "desc": "등하교 시간 초등학생 통행량이 급증하므로 시속 20km 이하로 감속 운행하십시오."
        }
    },
    {
        "id": 262,
        "prkplceNo": "PK-GWANGJU-022",
        "prkplceNm": "광주역 제2공영주차장",
        "latitude": 35.166341,
        "longitude": 126.910602,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "중",
        "price_per_hour": 1200,
        "description": "오피스 상업 밀집지역 빌딩 지하 주차장으로 주차 구획은 표준 규격이나 기둥 사각지대가 존재하므로 서행하십시오.",
        "tags": [
            "지하 주차",
            "기둥 인근 서행",
            "주중 혼잡"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.166652,
            "lng": 126.910853,
            "title": "광주역 제2공영주차장 인근 이면도로 불법 주정차 구역",
            "desc": "이면도로 양측에 불법 주정차가 심하여 양방향 교행이 불가능하니 양보 운전하십시오."
        }
    },
    {
        "id": 263,
        "prkplceNo": "PK-GWANGJU-023",
        "prkplceNm": "광주역 동측 노외주차장",
        "latitude": 35.167061,
        "longitude": 126.909625,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "상",
        "price_per_hour": 1500,
        "description": "진출입로 회전 구간과 램프폭이 다소 협소한 주차 빌딩입니다. 입출차 시 휠 긁힘과 범퍼 접촉에 특별히 유의해 주시기 바랍니다.",
        "tags": [
            "램프 협소",
            "급커브 주의",
            "출퇴근 혼잡"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.167146,
            "lng": 126.910016,
            "title": "광주역 동측 노외주차장 인근 사거리 꼬리물기 상습 구간",
            "desc": "신호 변경 시 꼬리물기 차량 및 무리한 진입 차량이 잦아 추돌 우려가 큽니다."
        }
    },
    {
        "id": 264,
        "prkplceNo": "PK-GWANGJU-024",
        "prkplceNm": "광주역 서측 지하주차장",
        "latitude": 35.167099,
        "longitude": 126.908215,
        "prkcmprt": 120,
        "curParkCnt": 84,
        "difficulty": "하",
        "price_per_hour": 2000,
        "description": "도로변에 평행으로 주차하는 노상 구역입니다. 주행 중인 뒤쪽 차량들의 흐름을 보며 안전하게 진입을 시도하셔야 합니다.",
        "tags": [
            "평행 주차",
            "도로변 노상",
            "대기 정체"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.16692,
            "lng": 126.908573,
            "title": "광주역 서측 지하주차장 인근 배달 이륜차 돌발 출몰 지역",
            "desc": "골목 코너 사각지대에서 오토바이가 급제동 없이 불쑥 튀어나올 수 있으니 방어운전 요망."
        }
    },
    {
        "id": 265,
        "prkplceNo": "PK-GWANGJU-025",
        "prkplceNm": "광주역 남측 노상주차장",
        "latitude": 35.166272,
        "longitude": 126.907017,
        "prkcmprt": 150,
        "curParkCnt": 112,
        "difficulty": "중",
        "price_per_hour": 1000,
        "description": "최신식 입체 주차타워로 차량용 엘리베이터 진입 시 타이어를 정렬하여 정교하게 조작해야 하며 출구 경사가 높은 편입니다.",
        "tags": [
            "주차타워",
            "넓은 진입로",
            "높은 출구 경사"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.165908,
            "lng": 126.907183,
            "title": "광주역 남측 노상주차장 인근 일방통행 역주행 주의 지점",
            "desc": "착오로 일방통행로에 진입하려는 역주행 차량이 존재할 수 있으니 표지판을 엄수하십시오."
        }
    },
    {
        "id": 266,
        "prkplceNo": "PK-GWANGJU-026",
        "prkplceNm": "광주역 북측 주차타워",
        "latitude": 35.164831,
        "longitude": 126.906681,
        "prkcmprt": 180,
        "curParkCnt": 144,
        "difficulty": "상",
        "price_per_hour": 1200,
        "description": "장애물이나 벽면 충돌 우려가 전혀 없는 넓은 야외 노외주차장으로 전면 및 후진 주차 실습에 최적의 요건을 제공합니다.",
        "tags": [
            "야외 노외",
            "초보 환영",
            "넓은 구획"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.164443,
            "lng": 126.906582,
            "title": "광주역 북측 주차타워 인근 광역 버스 환승 정체 교차로",
            "desc": "대형 노선 버스들의 우회전 궤적이 넓어 주행 차량을 위협할 수 있으니 안전거리를 넓게 확보하십시오."
        }
    },
    {
        "id": 267,
        "prkplceNo": "PK-GWANGJU-027",
        "prkplceNm": "광주역 역전 공영주차장",
        "latitude": 35.163398,
        "longitude": 126.907522,
        "prkcmprt": 200,
        "curParkCnt": 170,
        "difficulty": "하",
        "price_per_hour": 1500,
        "description": "상가 밀집 지역에 위치하여 주말 및 야간에 극도로 혼잡하며, 지하 램프 나선 코너가 좁아 기둥 사각지대에 주의해야 합니다.",
        "tags": [
            "나선형 램프",
            "만차 대기",
            "좁은 기둥"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.163158,
            "lng": 126.907202,
            "title": "광주역 역전 공영주차장 인근 택시 승강구역 차선 엉킴 지점",
            "desc": "픽업 및 대기 택시들이 하위 차선을 점유하여 급차선 변경 차량이 다수 발생합니다."
        }
    },
    {
        "id": 268,
        "prkplceNo": "PK-GWANGJU-028",
        "prkplceNm": "광주역 중앙 주차타워",
        "latitude": 35.162702,
        "longitude": 126.909307,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "중",
        "price_per_hour": 2000,
        "description": "지상 단층 평면 주차장으로 앞뒤 주차 폭에 충분한 여유 공간이 있어 초보자가 대형 SUV나 승용차를 대기 수월합니다.",
        "tags": [
            "지상 노외",
            "초보 적극추천",
            "장애물 없음"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.162716,
            "lng": 126.908907,
            "title": "광주역 중앙 주차타워 인근 전통시장 입구 보행자 무단횡단",
            "desc": "유모차 및 고령의 보행자분들이 수시로 도로를 건너므로 시야 확보 및 상시 정지 준비 필수."
        }
    },
    {
        "id": 269,
        "prkplceNo": "PK-GWANGJU-029",
        "prkplceNm": "광주역 야외 임시주차장",
        "latitude": 35.163209,
        "longitude": 126.911296,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "상",
        "price_per_hour": 1000,
        "description": "비즈니스 오피스 연계 주차장으로 주중 출퇴근 시간대에 다소 혼잡하지만 주차 규격선이 뚜렷하고 동선이 잘 정리되어 있습니다.",
        "tags": [
            "오피스 밀집",
            "표준 규격선",
            "수월한 출입"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.163471,
            "lng": 126.910994,
            "title": "광주역 야외 임시주차장 인근 지하차도 진출입로 병목 구간",
            "desc": "지하차도에서 지상으로 고속 합류하는 차량들의 돌출이 잦으니 비상등 점멸 대기하십시오."
        }
    },
    {
        "id": 270,
        "prkplceNo": "PK-GWANGJU-030",
        "prkplceNm": "광주역 골목 노상주차장",
        "latitude": 35.16485,
        "longitude": 126.912546,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "하",
        "price_per_hour": 1200,
        "description": "한적하고 조용한 공원 옆 야외 주차장으로 주말 산책객 방문 시간대를 제외하면 상시 여유롭고 안전한 주차가 가능합니다.",
        "tags": [
            "공원 주차장",
            "지상 노외",
            "초보 추천"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.165244,
            "lng": 126.912475,
            "title": "광주역 골목 노상주차장 인근 화물 탑차 조업 및 하역 정차",
            "desc": "택배 차량 및 화물차가 주차장 램프 출구를 침범 정차하므로 넓은 사각지대를 조심하세요."
        }
    },
    {
        "id": 271,
        "prkplceNo": "PK-GWANGJU-031",
        "prkplceNm": "문화전당 제1공영주차장",
        "latitude": 35.146,
        "longitude": 126.9236,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "하",
        "price_per_hour": 1000,
        "description": "넓고 쾌적한 지상 주차 공간으로 입출차 통로폭이 넓고 장애물이 없어 초보 운전자분들이 가장 편하게 이용할 수 있습니다.",
        "tags": [
            "초보 추천",
            "지상 평지",
            "진입 수월"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.1464,
            "lng": 126.9236,
            "title": "문화전당 제1공영주차장 인근 스쿨존 어린이 통행로",
            "desc": "등하교 시간 초등학생 통행량이 급증하므로 시속 20km 이하로 감속 운행하십시오."
        }
    },
    {
        "id": 272,
        "prkplceNo": "PK-GWANGJU-032",
        "prkplceNm": "문화전당 제2공영주차장",
        "latitude": 35.146941,
        "longitude": 126.923402,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "중",
        "price_per_hour": 1200,
        "description": "오피스 상업 밀집지역 빌딩 지하 주차장으로 주차 구획은 표준 규격이나 기둥 사각지대가 존재하므로 서행하십시오.",
        "tags": [
            "지하 주차",
            "기둥 인근 서행",
            "주중 혼잡"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.147252,
            "lng": 126.923653,
            "title": "문화전당 제2공영주차장 인근 이면도로 불법 주정차 구역",
            "desc": "이면도로 양측에 불법 주정차가 심하여 양방향 교행이 불가능하니 양보 운전하십시오."
        }
    },
    {
        "id": 273,
        "prkplceNo": "PK-GWANGJU-033",
        "prkplceNm": "문화전당 동측 노외주차장",
        "latitude": 35.147661,
        "longitude": 126.922425,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "상",
        "price_per_hour": 1500,
        "description": "진출입로 회전 구간과 램프폭이 다소 협소한 주차 빌딩입니다. 입출차 시 휠 긁힘과 범퍼 접촉에 특별히 유의해 주시기 바랍니다.",
        "tags": [
            "램프 협소",
            "급커브 주의",
            "출퇴근 혼잡"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.147746,
            "lng": 126.922816,
            "title": "문화전당 동측 노외주차장 인근 사거리 꼬리물기 상습 구간",
            "desc": "신호 변경 시 꼬리물기 차량 및 무리한 진입 차량이 잦아 추돌 우려가 큽니다."
        }
    },
    {
        "id": 274,
        "prkplceNo": "PK-GWANGJU-034",
        "prkplceNm": "문화전당 서측 지하주차장",
        "latitude": 35.147699,
        "longitude": 126.921015,
        "prkcmprt": 120,
        "curParkCnt": 84,
        "difficulty": "하",
        "price_per_hour": 2000,
        "description": "도로변에 평행으로 주차하는 노상 구역입니다. 주행 중인 뒤쪽 차량들의 흐름을 보며 안전하게 진입을 시도하셔야 합니다.",
        "tags": [
            "평행 주차",
            "도로변 노상",
            "대기 정체"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.14752,
            "lng": 126.921373,
            "title": "문화전당 서측 지하주차장 인근 배달 이륜차 돌발 출몰 지역",
            "desc": "골목 코너 사각지대에서 오토바이가 급제동 없이 불쑥 튀어나올 수 있으니 방어운전 요망."
        }
    },
    {
        "id": 275,
        "prkplceNo": "PK-GWANGJU-035",
        "prkplceNm": "문화전당 남측 노상주차장",
        "latitude": 35.146872,
        "longitude": 126.919817,
        "prkcmprt": 150,
        "curParkCnt": 112,
        "difficulty": "중",
        "price_per_hour": 1000,
        "description": "최신식 입체 주차타워로 차량용 엘리베이터 진입 시 타이어를 정렬하여 정교하게 조작해야 하며 출구 경사가 높은 편입니다.",
        "tags": [
            "주차타워",
            "넓은 진입로",
            "높은 출구 경사"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.146508,
            "lng": 126.919983,
            "title": "문화전당 남측 노상주차장 인근 일방통행 역주행 주의 지점",
            "desc": "착오로 일방통행로에 진입하려는 역주행 차량이 존재할 수 있으니 표지판을 엄수하십시오."
        }
    },
    {
        "id": 276,
        "prkplceNo": "PK-GWANGJU-036",
        "prkplceNm": "문화전당 북측 주차타워",
        "latitude": 35.145431,
        "longitude": 126.919481,
        "prkcmprt": 180,
        "curParkCnt": 144,
        "difficulty": "상",
        "price_per_hour": 1200,
        "description": "장애물이나 벽면 충돌 우려가 전혀 없는 넓은 야외 노외주차장으로 전면 및 후진 주차 실습에 최적의 요건을 제공합니다.",
        "tags": [
            "야외 노외",
            "초보 환영",
            "넓은 구획"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.145043,
            "lng": 126.919382,
            "title": "문화전당 북측 주차타워 인근 광역 버스 환승 정체 교차로",
            "desc": "대형 노선 버스들의 우회전 궤적이 넓어 주행 차량을 위협할 수 있으니 안전거리를 넓게 확보하십시오."
        }
    },
    {
        "id": 277,
        "prkplceNo": "PK-GWANGJU-037",
        "prkplceNm": "문화전당 역전 공영주차장",
        "latitude": 35.143998,
        "longitude": 126.920322,
        "prkcmprt": 200,
        "curParkCnt": 170,
        "difficulty": "하",
        "price_per_hour": 1500,
        "description": "상가 밀집 지역에 위치하여 주말 및 야간에 극도로 혼잡하며, 지하 램프 나선 코너가 좁아 기둥 사각지대에 주의해야 합니다.",
        "tags": [
            "나선형 램프",
            "만차 대기",
            "좁은 기둥"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.143758,
            "lng": 126.920002,
            "title": "문화전당 역전 공영주차장 인근 택시 승강구역 차선 엉킴 지점",
            "desc": "픽업 및 대기 택시들이 하위 차선을 점유하여 급차선 변경 차량이 다수 발생합니다."
        }
    },
    {
        "id": 278,
        "prkplceNo": "PK-GWANGJU-038",
        "prkplceNm": "문화전당 중앙 주차타워",
        "latitude": 35.143302,
        "longitude": 126.922107,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "중",
        "price_per_hour": 2000,
        "description": "지상 단층 평면 주차장으로 앞뒤 주차 폭에 충분한 여유 공간이 있어 초보자가 대형 SUV나 승용차를 대기 수월합니다.",
        "tags": [
            "지상 노외",
            "초보 적극추천",
            "장애물 없음"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.143316,
            "lng": 126.921707,
            "title": "문화전당 중앙 주차타워 인근 전통시장 입구 보행자 무단횡단",
            "desc": "유모차 및 고령의 보행자분들이 수시로 도로를 건너므로 시야 확보 및 상시 정지 준비 필수."
        }
    },
    {
        "id": 279,
        "prkplceNo": "PK-GWANGJU-039",
        "prkplceNm": "문화전당 야외 임시주차장",
        "latitude": 35.143809,
        "longitude": 126.924096,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "상",
        "price_per_hour": 1000,
        "description": "비즈니스 오피스 연계 주차장으로 주중 출퇴근 시간대에 다소 혼잡하지만 주차 규격선이 뚜렷하고 동선이 잘 정리되어 있습니다.",
        "tags": [
            "오피스 밀집",
            "표준 규격선",
            "수월한 출입"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.144071,
            "lng": 126.923794,
            "title": "문화전당 야외 임시주차장 인근 지하차도 진출입로 병목 구간",
            "desc": "지하차도에서 지상으로 고속 합류하는 차량들의 돌출이 잦으니 비상등 점멸 대기하십시오."
        }
    },
    {
        "id": 280,
        "prkplceNo": "PK-GWANGJU-040",
        "prkplceNm": "문화전당 골목 노상주차장",
        "latitude": 35.14545,
        "longitude": 126.925346,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "하",
        "price_per_hour": 1200,
        "description": "한적하고 조용한 공원 옆 야외 주차장으로 주말 산책객 방문 시간대를 제외하면 상시 여유롭고 안전한 주차가 가능합니다.",
        "tags": [
            "공원 주차장",
            "지상 노외",
            "초보 추천"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.145844,
            "lng": 126.925275,
            "title": "문화전당 골목 노상주차장 인근 화물 탑차 조업 및 하역 정차",
            "desc": "택배 차량 및 화물차가 주차장 램프 출구를 침범 정차하므로 넓은 사각지대를 조심하세요."
        }
    },
    {
        "id": 281,
        "prkplceNo": "PK-GWANGJU-041",
        "prkplceNm": "전남대 정문 제1공영주차장",
        "latitude": 35.1768,
        "longitude": 126.9096,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "하",
        "price_per_hour": 1000,
        "description": "넓고 쾌적한 지상 주차 공간으로 입출차 통로폭이 넓고 장애물이 없어 초보 운전자분들이 가장 편하게 이용할 수 있습니다.",
        "tags": [
            "초보 추천",
            "지상 평지",
            "진입 수월"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.1772,
            "lng": 126.9096,
            "title": "전남대 정문 제1공영주차장 인근 스쿨존 어린이 통행로",
            "desc": "등하교 시간 초등학생 통행량이 급증하므로 시속 20km 이하로 감속 운행하십시오."
        }
    },
    {
        "id": 282,
        "prkplceNo": "PK-GWANGJU-042",
        "prkplceNm": "전남대 정문 제2공영주차장",
        "latitude": 35.177741,
        "longitude": 126.909402,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "중",
        "price_per_hour": 1000,
        "description": "오피스 상업 밀집지역 빌딩 지하 주차장으로 주차 구획은 표준 규격이나 기둥 사각지대가 존재하므로 서행하십시오.",
        "tags": [
            "지하 주차",
            "기둥 인근 서행",
            "주중 혼잡"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.178052,
            "lng": 126.909653,
            "title": "전남대 정문 제2공영주차장 인근 이면도로 불법 주정차 구역",
            "desc": "이면도로 양측에 불법 주정차가 심하여 양방향 교행이 불가능하니 양보 운전하십시오."
        }
    },
    {
        "id": 283,
        "prkplceNo": "PK-GWANGJU-043",
        "prkplceNm": "전남대 정문 동측 노외주차장",
        "latitude": 35.178461,
        "longitude": 126.908425,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "상",
        "price_per_hour": 1000,
        "description": "진출입로 회전 구간과 램프폭이 다소 협소한 주차 빌딩입니다. 입출차 시 휠 긁힘과 범퍼 접촉에 특별히 유의해 주시기 바랍니다.",
        "tags": [
            "램프 협소",
            "급커브 주의",
            "출퇴근 혼잡"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.178546,
            "lng": 126.908816,
            "title": "전남대 정문 동측 노외주차장 인근 사거리 꼬리물기 상습 구간",
            "desc": "신호 변경 시 꼬리물기 차량 및 무리한 진입 차량이 잦아 추돌 우려가 큽니다."
        }
    },
    {
        "id": 284,
        "prkplceNo": "PK-GWANGJU-044",
        "prkplceNm": "전남대 정문 서측 지하주차장",
        "latitude": 35.178499,
        "longitude": 126.907015,
        "prkcmprt": 120,
        "curParkCnt": 84,
        "difficulty": "하",
        "price_per_hour": 1000,
        "description": "도로변에 평행으로 주차하는 노상 구역입니다. 주행 중인 뒤쪽 차량들의 흐름을 보며 안전하게 진입을 시도하셔야 합니다.",
        "tags": [
            "평행 주차",
            "도로변 노상",
            "대기 정체"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.17832,
            "lng": 126.907373,
            "title": "전남대 정문 서측 지하주차장 인근 배달 이륜차 돌발 출몰 지역",
            "desc": "골목 코너 사각지대에서 오토바이가 급제동 없이 불쑥 튀어나올 수 있으니 방어운전 요망."
        }
    },
    {
        "id": 285,
        "prkplceNo": "PK-GWANGJU-045",
        "prkplceNm": "전남대 정문 남측 노상주차장",
        "latitude": 35.177672,
        "longitude": 126.905817,
        "prkcmprt": 150,
        "curParkCnt": 112,
        "difficulty": "중",
        "price_per_hour": 1000,
        "description": "최신식 입체 주차타워로 차량용 엘리베이터 진입 시 타이어를 정렬하여 정교하게 조작해야 하며 출구 경사가 높은 편입니다.",
        "tags": [
            "주차타워",
            "넓은 진입로",
            "높은 출구 경사"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.177308,
            "lng": 126.905983,
            "title": "전남대 정문 남측 노상주차장 인근 일방통행 역주행 주의 지점",
            "desc": "착오로 일방통행로에 진입하려는 역주행 차량이 존재할 수 있으니 표지판을 엄수하십시오."
        }
    },
    {
        "id": 286,
        "prkplceNo": "PK-GWANGJU-046",
        "prkplceNm": "전남대 정문 북측 주차타워",
        "latitude": 35.176231,
        "longitude": 126.905481,
        "prkcmprt": 180,
        "curParkCnt": 144,
        "difficulty": "상",
        "price_per_hour": 1000,
        "description": "장애물이나 벽면 충돌 우려가 전혀 없는 넓은 야외 노외주차장으로 전면 및 후진 주차 실습에 최적의 요건을 제공합니다.",
        "tags": [
            "야외 노외",
            "초보 환영",
            "넓은 구획"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.175843,
            "lng": 126.905382,
            "title": "전남대 정문 북측 주차타워 인근 광역 버스 환승 정체 교차로",
            "desc": "대형 노선 버스들의 우회전 궤적이 넓어 주행 차량을 위협할 수 있으니 안전거리를 넓게 확보하십시오."
        }
    },
    {
        "id": 287,
        "prkplceNo": "PK-GWANGJU-047",
        "prkplceNm": "전남대 정문 역전 공영주차장",
        "latitude": 35.174798,
        "longitude": 126.906322,
        "prkcmprt": 200,
        "curParkCnt": 170,
        "difficulty": "하",
        "price_per_hour": 1000,
        "description": "상가 밀집 지역에 위치하여 주말 및 야간에 극도로 혼잡하며, 지하 램프 나선 코너가 좁아 기둥 사각지대에 주의해야 합니다.",
        "tags": [
            "나선형 램프",
            "만차 대기",
            "좁은 기둥"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.174558,
            "lng": 126.906002,
            "title": "전남대 정문 역전 공영주차장 인근 택시 승강구역 차선 엉킴 지점",
            "desc": "픽업 및 대기 택시들이 하위 차선을 점유하여 급차선 변경 차량이 다수 발생합니다."
        }
    },
    {
        "id": 288,
        "prkplceNo": "PK-GWANGJU-048",
        "prkplceNm": "전남대 정문 중앙 주차타워",
        "latitude": 35.174102,
        "longitude": 126.908107,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "중",
        "price_per_hour": 1000,
        "description": "지상 단층 평면 주차장으로 앞뒤 주차 폭에 충분한 여유 공간이 있어 초보자가 대형 SUV나 승용차를 대기 수월합니다.",
        "tags": [
            "지상 노외",
            "초보 적극추천",
            "장애물 없음"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.174116,
            "lng": 126.907707,
            "title": "전남대 정문 중앙 주차타워 인근 전통시장 입구 보행자 무단횡단",
            "desc": "유모차 및 고령의 보행자분들이 수시로 도로를 건너므로 시야 확보 및 상시 정지 준비 필수."
        }
    },
    {
        "id": 289,
        "prkplceNo": "PK-GWANGJU-049",
        "prkplceNm": "전남대 정문 야외 임시주차장",
        "latitude": 35.174609,
        "longitude": 126.910096,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "상",
        "price_per_hour": 1000,
        "description": "비즈니스 오피스 연계 주차장으로 주중 출퇴근 시간대에 다소 혼잡하지만 주차 규격선이 뚜렷하고 동선이 잘 정리되어 있습니다.",
        "tags": [
            "오피스 밀집",
            "표준 규격선",
            "수월한 출입"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.174871,
            "lng": 126.909794,
            "title": "전남대 정문 야외 임시주차장 인근 지하차도 진출입로 병목 구간",
            "desc": "지하차도에서 지상으로 고속 합류하는 차량들의 돌출이 잦으니 비상등 점멸 대기하십시오."
        }
    },
    {
        "id": 290,
        "prkplceNo": "PK-GWANGJU-050",
        "prkplceNm": "전남대 정문 골목 노상주차장",
        "latitude": 35.17625,
        "longitude": 126.911346,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "하",
        "price_per_hour": 1000,
        "description": "한적하고 조용한 공원 옆 야외 주차장으로 주말 산책객 방문 시간대를 제외하면 상시 여유롭고 안전한 주차가 가능합니다.",
        "tags": [
            "공원 주차장",
            "지상 노외",
            "초보 추천"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.176644,
            "lng": 126.911275,
            "title": "전남대 정문 골목 노상주차장 인근 화물 탑차 조업 및 하역 정차",
            "desc": "택배 차량 및 화물차가 주차장 램프 출구를 침범 정차하므로 넓은 사각지대를 조심하세요."
        }
    },
    {
        "id": 291,
        "prkplceNo": "PK-GWANGJU-051",
        "prkplceNm": "광주시청 제1공영주차장",
        "latitude": 35.1601,
        "longitude": 126.8531,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "하",
        "price_per_hour": 1000,
        "description": "넓고 쾌적한 지상 주차 공간으로 입출차 통로폭이 넓고 장애물이 없어 초보 운전자분들이 가장 편하게 이용할 수 있습니다.",
        "tags": [
            "초보 추천",
            "지상 평지",
            "진입 수월"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.1605,
            "lng": 126.8531,
            "title": "광주시청 제1공영주차장 인근 스쿨존 어린이 통행로",
            "desc": "등하교 시간 초등학생 통행량이 급증하므로 시속 20km 이하로 감속 운행하십시오."
        }
    },
    {
        "id": 292,
        "prkplceNo": "PK-GWANGJU-052",
        "prkplceNm": "광주시청 제2공영주차장",
        "latitude": 35.161041,
        "longitude": 126.852902,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "중",
        "price_per_hour": 1200,
        "description": "오피스 상업 밀집지역 빌딩 지하 주차장으로 주차 구획은 표준 규격이나 기둥 사각지대가 존재하므로 서행하십시오.",
        "tags": [
            "지하 주차",
            "기둥 인근 서행",
            "주중 혼잡"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.161352,
            "lng": 126.853153,
            "title": "광주시청 제2공영주차장 인근 이면도로 불법 주정차 구역",
            "desc": "이면도로 양측에 불법 주정차가 심하여 양방향 교행이 불가능하니 양보 운전하십시오."
        }
    },
    {
        "id": 293,
        "prkplceNo": "PK-GWANGJU-053",
        "prkplceNm": "광주시청 동측 노외주차장",
        "latitude": 35.161761,
        "longitude": 126.851925,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "상",
        "price_per_hour": 1500,
        "description": "진출입로 회전 구간과 램프폭이 다소 협소한 주차 빌딩입니다. 입출차 시 휠 긁힘과 범퍼 접촉에 특별히 유의해 주시기 바랍니다.",
        "tags": [
            "램프 협소",
            "급커브 주의",
            "출퇴근 혼잡"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.161846,
            "lng": 126.852316,
            "title": "광주시청 동측 노외주차장 인근 사거리 꼬리물기 상습 구간",
            "desc": "신호 변경 시 꼬리물기 차량 및 무리한 진입 차량이 잦아 추돌 우려가 큽니다."
        }
    },
    {
        "id": 294,
        "prkplceNo": "PK-GWANGJU-054",
        "prkplceNm": "광주시청 서측 지하주차장",
        "latitude": 35.161799,
        "longitude": 126.850515,
        "prkcmprt": 120,
        "curParkCnt": 84,
        "difficulty": "하",
        "price_per_hour": 2000,
        "description": "도로변에 평행으로 주차하는 노상 구역입니다. 주행 중인 뒤쪽 차량들의 흐름을 보며 안전하게 진입을 시도하셔야 합니다.",
        "tags": [
            "평행 주차",
            "도로변 노상",
            "대기 정체"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.16162,
            "lng": 126.850873,
            "title": "광주시청 서측 지하주차장 인근 배달 이륜차 돌발 출몰 지역",
            "desc": "골목 코너 사각지대에서 오토바이가 급제동 없이 불쑥 튀어나올 수 있으니 방어운전 요망."
        }
    },
    {
        "id": 295,
        "prkplceNo": "PK-GWANGJU-055",
        "prkplceNm": "광주시청 남측 노상주차장",
        "latitude": 35.160972,
        "longitude": 126.849317,
        "prkcmprt": 150,
        "curParkCnt": 112,
        "difficulty": "중",
        "price_per_hour": 1000,
        "description": "최신식 입체 주차타워로 차량용 엘리베이터 진입 시 타이어를 정렬하여 정교하게 조작해야 하며 출구 경사가 높은 편입니다.",
        "tags": [
            "주차타워",
            "넓은 진입로",
            "높은 출구 경사"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.160608,
            "lng": 126.849483,
            "title": "광주시청 남측 노상주차장 인근 일방통행 역주행 주의 지점",
            "desc": "착오로 일방통행로에 진입하려는 역주행 차량이 존재할 수 있으니 표지판을 엄수하십시오."
        }
    },
    {
        "id": 296,
        "prkplceNo": "PK-GWANGJU-056",
        "prkplceNm": "광주시청 북측 주차타워",
        "latitude": 35.159531,
        "longitude": 126.848981,
        "prkcmprt": 180,
        "curParkCnt": 144,
        "difficulty": "상",
        "price_per_hour": 1200,
        "description": "장애물이나 벽면 충돌 우려가 전혀 없는 넓은 야외 노외주차장으로 전면 및 후진 주차 실습에 최적의 요건을 제공합니다.",
        "tags": [
            "야외 노외",
            "초보 환영",
            "넓은 구획"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.159143,
            "lng": 126.848882,
            "title": "광주시청 북측 주차타워 인근 광역 버스 환승 정체 교차로",
            "desc": "대형 노선 버스들의 우회전 궤적이 넓어 주행 차량을 위협할 수 있으니 안전거리를 넓게 확보하십시오."
        }
    },
    {
        "id": 297,
        "prkplceNo": "PK-GWANGJU-057",
        "prkplceNm": "광주시청 역전 공영주차장",
        "latitude": 35.158098,
        "longitude": 126.849822,
        "prkcmprt": 200,
        "curParkCnt": 170,
        "difficulty": "하",
        "price_per_hour": 1500,
        "description": "상가 밀집 지역에 위치하여 주말 및 야간에 극도로 혼잡하며, 지하 램프 나선 코너가 좁아 기둥 사각지대에 주의해야 합니다.",
        "tags": [
            "나선형 램프",
            "만차 대기",
            "좁은 기둥"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.157858,
            "lng": 126.849502,
            "title": "광주시청 역전 공영주차장 인근 택시 승강구역 차선 엉킴 지점",
            "desc": "픽업 및 대기 택시들이 하위 차선을 점유하여 급차선 변경 차량이 다수 발생합니다."
        }
    },
    {
        "id": 298,
        "prkplceNo": "PK-GWANGJU-058",
        "prkplceNm": "광주시청 중앙 주차타워",
        "latitude": 35.157402,
        "longitude": 126.851607,
        "prkcmprt": 60,
        "curParkCnt": 24,
        "difficulty": "중",
        "price_per_hour": 2000,
        "description": "지상 단층 평면 주차장으로 앞뒤 주차 폭에 충분한 여유 공간이 있어 초보자가 대형 SUV나 승용차를 대기 수월합니다.",
        "tags": [
            "지상 노외",
            "초보 적극추천",
            "장애물 없음"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.157416,
            "lng": 126.851207,
            "title": "광주시청 중앙 주차타워 인근 전통시장 입구 보행자 무단횡단",
            "desc": "유모차 및 고령의 보행자분들이 수시로 도로를 건너므로 시야 확보 및 상시 정지 준비 필수."
        }
    },
    {
        "id": 299,
        "prkplceNo": "PK-GWANGJU-059",
        "prkplceNm": "광주시청 야외 임시주차장",
        "latitude": 35.157909,
        "longitude": 126.853596,
        "prkcmprt": 80,
        "curParkCnt": 40,
        "difficulty": "상",
        "price_per_hour": 1000,
        "description": "비즈니스 오피스 연계 주차장으로 주중 출퇴근 시간대에 다소 혼잡하지만 주차 규격선이 뚜렷하고 동선이 잘 정리되어 있습니다.",
        "tags": [
            "오피스 밀집",
            "표준 규격선",
            "수월한 출입"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.158171,
            "lng": 126.853294,
            "title": "광주시청 야외 임시주차장 인근 지하차도 진출입로 병목 구간",
            "desc": "지하차도에서 지상으로 고속 합류하는 차량들의 돌출이 잦으니 비상등 점멸 대기하십시오."
        }
    },
    {
        "id": 300,
        "prkplceNo": "PK-GWANGJU-060",
        "prkplceNm": "광주시청 골목 노상주차장",
        "latitude": 35.15955,
        "longitude": 126.854846,
        "prkcmprt": 100,
        "curParkCnt": 60,
        "difficulty": "하",
        "price_per_hour": 1200,
        "description": "한적하고 조용한 공원 옆 야외 주차장으로 주말 산책객 방문 시간대를 제외하면 상시 여유롭고 안전한 주차가 가능합니다.",
        "tags": [
            "공원 주차장",
            "지상 노외",
            "초보 추천"
        ],
        "region": "광주",
        "dangerZone": {
            "lat": 35.159944,
            "lng": 126.854775,
            "title": "광주시청 골목 노상주차장 인근 화물 탑차 조업 및 하역 정차",
            "desc": "택배 차량 및 화물차가 주차장 램프 출구를 침범 정차하므로 넓은 사각지대를 조심하세요."
        }
    }
]

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/parking-lots')
def get_parking_lots():
    # Update occupancy randomly
    for lot in parking_lots_db:
        jitter = random.choice([-2, -1, 0, 1, 2])
        new_occupied = lot["curParkCnt"] + jitter
        lot["curParkCnt"] = max(0, min(lot["prkcmprt"], new_occupied))
        
    # Build list to return (containing both public API keys and frontend compatible keys)
    response_data = []
    for lot in parking_lots_db:
        available = lot["prkcmprt"] - lot["curParkCnt"]
        ratio = available / lot["prkcmprt"]
        if ratio >= 0.5:
            congestion = "여유"
        elif ratio >= 0.1:
            congestion = "보통"
        else:
            congestion = "혼잡"
        
        # Determine difficulty description
        if lot["difficulty"] == "하":
            diff_desc = "난이도 하 (초보 추천)"
        elif lot["difficulty"] == "중":
            diff_desc = "난이도 중 (일반 보통)"
        else:
            diff_desc = "난이도 상 (좁고 위험)"
            
        response_data.append({
            # Standard Public API keys
            "prkplceNo": lot["prkplceNo"],
            "prkplceNm": lot["prkplceNm"],
            "latitude": lot["latitude"],
            "longitude": lot["longitude"],
            "prkcmprt": lot["prkcmprt"],
            "curParkCnt": lot["curParkCnt"],
            
            # Client compatible keys
            "id": lot["id"],
            "name": lot["prkplceNm"],
            "lat": lot["latitude"],
            "lng": lot["longitude"],
            "capacity_total": lot["prkcmprt"],
            "capacity_available": available,
            "difficulty": lot["difficulty"],
            "difficulty_desc": diff_desc,
            "congestion": congestion,
            "price_per_hour": lot["price_per_hour"],
            "description": lot["description"],
            "tags": lot["tags"],
            "region": lot["region"],
            "dangerZone": lot["dangerZone"]
        })
    return jsonify(response_data)


@app.route('/api/route')
def get_route():
    start_lng = request.args.get('start_lng')
    start_lat = request.args.get('start_lat')
    dest_lng = request.args.get('dest_lng')
    dest_lat = request.args.get('dest_lat')
    
    if not all([start_lng, start_lat, dest_lng, dest_lat]):
        return jsonify({"code": "InvalidParameters"}), 400

    # 1. Try TMAP Routes API first (if TMAP_APP_KEY is set)
    if TMAP_APP_KEY and TMAP_APP_KEY.strip():
        tmap_url = "https://apis.openapi.sk.com/tmap/routes?version=1"
        req_body = {
            "startX": float(start_lng),
            "startY": float(start_lat),
            "endX": float(dest_lng),
            "endY": float(dest_lat),
            "startName": "출발지",
            "endName": "목적지",
            "reqCoordType": "WGS84GEO",
            "resCoordType": "WGS84GEO"
        }
        
        headers = {
            "appKey": TMAP_APP_KEY.strip(),
            "Content-Type": "application/json",
            "Accept": "application/json"
        }
        
        try:
            req_data = json.dumps(req_body).encode('utf-8')
            req = urllib.request.Request(tmap_url, data=req_data, headers=headers, method='POST')
            with urllib.request.urlopen(req, timeout=5) as response:
                if response.status == 200:
                    data = json.loads(response.read().decode('utf-8'))
                    features = data.get("features", [])
                    
                    if features:
                        # Extract total distance and time from first feature
                        first_props = features[0].get("properties", {})
                        distance = first_props.get("totalDistance", 0)
                        duration = first_props.get("totalTime", 0)
                        
                        points = []
                        instruction = "안내 경로를 따라 주행을 시작합니다."
                        direction_icon = "fa-solid fa-turn-up"
                        
                        found_instruction = False
                        for feat in features:
                            geom = feat.get("geometry", {})
                            props = feat.get("properties", {})
                            geom_type = geom.get("type")
                            
                            # Parse coordinates
                            if geom_type == "LineString":
                                coords = geom.get("coordinates", [])
                                for c in coords:
                                    points.append([c[1], c[0]]) # convert [lng, lat] to [lat, lng]
                                    
                            elif geom_type == "Point":
                                if not found_instruction:
                                    desc = props.get("description", "")
                                    turn = props.get("turnType", 0)
                                    if desc and "출발" not in desc and "경로" not in desc:
                                        instruction = desc
                                        found_instruction = True
                                        
                                        if turn == 12:
                                            direction_icon = "fa-solid fa-turn-left"
                                        elif turn == 13:
                                            direction_icon = "fa-solid fa-turn-right"
                                        elif turn == 14:
                                            direction_icon = "fa-solid fa-arrow-rotate-left"
                                        elif turn in [16, 17]:
                                            direction_icon = "fa-solid fa-turn-left"
                                        elif turn in [18, 19]:
                                            direction_icon = "fa-solid fa-turn-right"
                                            
                        if not found_instruction and features:
                            for feat in features:
                                desc = feat.get("properties", {}).get("description")
                                if desc:
                                    instruction = desc
                                    break
                                    
                        return jsonify({
                            "code": "Ok",
                            "source": "tmap",
                            "points": points,
                            "distance": distance,
                            "duration": duration,
                            "instruction": instruction,
                            "direction_icon": direction_icon
                        })
        except Exception as e:
            print("TMAP Directions API error, falling back to OSRM:", e)

    # 2. Fallback to OSRM Directions API (road-following coordinates)
    osrm_url = f"https://router.project-osrm.org/route/v1/driving/{start_lng},{start_lat};{dest_lng},{dest_lat}?overview=full&geometries=geojson&steps=true"
    try:
        req = urllib.request.Request(osrm_url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=5) as response:
            data = json.loads(response.read().decode('utf-8'))
            if data.get("code") == "Ok" and "routes" in data and len(data["routes"]) > 0:
                route = data["routes"][0]
                distance = route.get("distance", 0)
                duration = route.get("duration", 0)
                
                coords = route.get("geometry", {}).get("coordinates", [])
                points = [[c[1], c[0]] for c in coords]
                
                instruction = "대로변 직진 후 교통 신호를 따라 진입"
                direction_icon = "fa-solid fa-turn-up"
                
                legs = route.get("legs", [])
                if legs:
                    steps = legs[0].get("steps", [])
                    first_real_step = None
                    for step in steps:
                        m = step.get("maneuver", {})
                        if m.get("type") != "depart" and step.get("name"):
                            first_real_step = step
                            break
                    
                    if first_real_step:
                        step_name = first_real_step.get("name", "")
                        modifier = first_real_step.get("maneuver", {}).get("modifier", "")
                        
                        turn_action = "직진"
                        if "left" in modifier:
                            turn_action = "좌회전"
                            direction_icon = "fa-solid fa-turn-left"
                        elif "right" in modifier:
                            turn_action = "우회전"
                            direction_icon = "fa-solid fa-turn-right"
                        elif "uturn" in modifier:
                            turn_action = "유턴"
                            direction_icon = "fa-solid fa-arrow-rotate-left"
                            
                        instruction = f"{step_name} 방면 {turn_action} 후 300m 앞 진입"
                    else:
                        hash_val = int(float(start_lat) * 10000)
                        fallback_directions = [
                            "창원대로 사거리 방면 좌회전 후 300m 앞 진입",
                            "사림로 교차로 방면 우회전 후 200m 앞 진입",
                            "대학본부 방면 직진 후 우회전하여 주차장 진입",
                            "경남도의회 삼거리 방면 우회전 후 서행 진입"
                        ]
                        instruction = fallback_directions[hash_val % len(fallback_directions)]
                        
                return jsonify({
                    "code": "Ok",
                    "source": "osrm",
                    "points": points,
                    "distance": distance,
                    "duration": duration,
                    "instruction": instruction,
                    "direction_icon": direction_icon
                })
    except Exception as e:
        print("OSRM Fallback API error:", e)

    # 3. Last resort fallback
    points = [
        [float(start_lat), float(start_lng)],
        [float(start_lat), float(dest_lng)],
        [float(dest_lat), float(dest_lng)]
    ]
    return jsonify({
        "code": "Ok",
        "source": "fallback",
        "points": points,
        "distance": 850,
        "duration": 240,
        "instruction": "창원대로 사거리 방면 좌회전 후 300m 앞 진입 (데모 안전 안내)",
        "direction_icon": "fa-solid fa-turn-left"
    })

import urllib.parse
import random

# ==========================================
# [카카오페이 테스트(Sandbox) 결제 API 연동]
# 사업자 등록증 없이 TC0ONETIME 가상 CID를 활용해 연동 테스트를 진행합니다.
# 카카오페이 개발자센터에서 발급받은 Secret Key(dev)가 있다면 아래 입력하십시오.
# 비어있을 경우, 데모용 카카오페이 가상 결제창(노란색 테마)으로 자동 대체 실행됩니다.
# ==========================================
KAKAOPAY_SECRET_KEY = ""

kakaopay_transactions = {}

@app.route('/api/payment/ready', methods=['POST'])
def payment_ready():
    data = request.get_json() or {}
    lot_id = data.get("lot_id")
    custom_name = data.get("name")
    custom_price = data.get("price")
    
    lot = next((item for item in parking_lots_db if item["id"] == lot_id), None)
    
    if lot:
        item_name = f"{lot['prkplceNm']} 사전결제"
        total_amount = lot["price_per_hour"]
    elif custom_name and custom_price is not None:
        item_name = f"{custom_name} 사전결제"
        total_amount = int(custom_price)
    else:
        return jsonify({"error": "Lot not found"}), 404
        
    if custom_price is not None:
        total_amount = int(custom_price)
        
    partner_order_id = f"order_{lot_id}_{random.randint(100000, 999999)}"
    partner_user_id = f"user_{random.randint(100000, 999999)}"
    
    host_url = request.host_url
    approval_url = f"{host_url}api/payment/approve?partner_order_id={partner_order_id}&partner_user_id={partner_user_id}&lot_id={lot_id}"
    cancel_url = f"{host_url}api/payment/cancel"
    fail_url = f"{host_url}api/payment/fail"
    
    if KAKAOPAY_SECRET_KEY and KAKAOPAY_SECRET_KEY.strip():
        url = "https://open-api.kakaopay.com/online/v1/payment/ready"
        headers = {
            "Authorization": f"SECRET_KEY {KAKAOPAY_SECRET_KEY.strip()}",
            "Content-Type": "application/json"
        }
        body = {
            "cid": "TC0ONETIME",
            "partner_order_id": partner_order_id,
            "partner_user_id": partner_user_id,
            "item_name": item_name,
            "quantity": 1,
            "total_amount": total_amount,
            "tax_free_amount": 0,
            "approval_url": approval_url,
            "cancel_url": cancel_url,
            "fail_url": fail_url
        }
        try:
            req_data = json.dumps(body).encode('utf-8')
            req = urllib.request.Request(url, data=req_data, headers=headers, method='POST')
            with urllib.request.urlopen(req, timeout=5) as response:
                res_body = json.loads(response.read().decode('utf-8'))
                tid = res_body.get("tid")
                next_url = res_body.get("next_redirect_pc_url")
                
                kakaopay_transactions[tid] = {
                    "partner_order_id": partner_order_id,
                    "partner_user_id": partner_user_id,
                    "lot_id": lot_id,
                    "amount": total_amount
                }
                return jsonify({
                    "tid": tid,
                    "next_redirect_pc_url": next_url,
                    "is_mock": False
                })
        except Exception as e:
            print("KakaoPay API Error, falling back to mock:", e)
            pass
            
    tid = f"T_{random.randint(10000000, 99999999)}"
    mock_url = f"{host_url}api/payment/mock-ready?tid={tid}&lot_name={urllib.parse.quote(item_name)}&amount={total_amount}&approval_url={urllib.parse.quote(approval_url)}&cancel_url={urllib.parse.quote(cancel_url)}&fail_url={urllib.parse.quote(fail_url)}"
    
    kakaopay_transactions[tid] = {
        "partner_order_id": partner_order_id,
        "partner_user_id": partner_user_id,
        "lot_id": lot_id,
        "amount": total_amount
    }
    
    return jsonify({
        "tid": tid,
        "next_redirect_pc_url": mock_url,
        "is_mock": True
    })

@app.route('/api/payment/mock-ready')
def payment_mock_ready():
    tid = request.args.get("tid")
    lot_name = request.args.get("lot_name", "주차장 사전결제")
    amount = request.args.get("amount", "0")
    approval_url = request.args.get("approval_url")
    cancel_url = request.args.get("cancel_url")
    fail_url = request.args.get("fail_url")
    
    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>카카오페이 결제창</title>
        <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&family=Noto+Sans+KR:wght@400;500;700&display=swap" rel="stylesheet">
        <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
        <style>
            body {{
                margin: 0;
                padding: 0;
                background-color: #f7f7f7;
                font-family: 'Noto Sans KR', sans-serif;
                display: flex;
                justify-content: center;
                align-items: center;
                min-height: 100vh;
            }}
            .pay-container {{
                width: 100%;
                max-width: 420px;
                background: white;
                border-radius: 16px;
                box-shadow: 0 10px 25px rgba(0,0,0,0.08);
                overflow: hidden;
                border: 1px solid #e0e0e0;
            }}
            .pay-header {{
                background-color: #fee500;
                padding: 24px;
                text-align: center;
                position: relative;
            }}
            .pay-header .logo {{
                font-weight: 900;
                font-size: 22px;
                color: #1a1a1a;
                letter-spacing: -1px;
                display: flex;
                align-items: center;
                justify-content: center;
                gap: 6px;
            }}
            .pay-header .logo i {{
                color: #3c1e1e;
            }}
            .pay-body {{
                padding: 24px;
            }}
            .pay-info {{
                background-color: #f8fafc;
                border-radius: 12px;
                padding: 16px;
                margin-bottom: 24px;
                border: 1px dashed #e2e8f0;
            }}
            .info-row {{
                display: flex;
                justify-content: space-between;
                margin-bottom: 10px;
                font-size: 14px;
            }}
            .info-row:last-child {{
                margin-bottom: 0;
            }}
            .info-label {{
                color: #64748b;
            }}
            .info-value {{
                font-weight: 700;
                color: #1e293b;
            }}
            .qr-section {{
                text-align: center;
                margin-bottom: 24px;
                display: flex;
                flex-direction: column;
                align-items: center;
            }}
            .qr-box {{
                background: white;
                padding: 16px;
                border-radius: 12px;
                border: 1px solid #e2e8f0;
                display: inline-block;
                box-shadow: 0 4px 12px rgba(0,0,0,0.03);
            }}
            .qr-image {{
                width: 150px;
                height: 150px;
                background-color: #eee;
                display: flex;
                justify-content: center;
                align-items: center;
            }}
            .qr-text {{
                margin-top: 12px;
                font-size: 12px;
                color: #64748b;
            }}
            .btn-pay-action {{
                width: 100%;
                background-color: #fee500;
                color: #1a1a1a;
                border: none;
                border-radius: 12px;
                padding: 14px;
                font-size: 16px;
                font-weight: 700;
                cursor: pointer;
                transition: all 0.2s;
                margin-bottom: 12px;
                display: flex;
                justify-content: center;
                align-items: center;
                gap: 8px;
            }}
            .btn-pay-action:hover {{
                background-color: #ecd500;
                transform: translateY(-1px);
            }}
            .btn-cancel {{
                width: 100%;
                background-color: transparent;
                color: #64748b;
                border: 1px solid #cbd5e1;
                border-radius: 12px;
                padding: 12px;
                font-size: 14px;
                font-weight: 500;
                cursor: pointer;
                transition: all 0.2s;
            }}
            .btn-cancel:hover {{
                background-color: #f1f5f9;
                color: #334155;
            }}
        </style>
    </head>
    <body>
        <div class="pay-container">
            <div class="pay-header">
                <div class="logo">
                    <i class="fa-solid fa-comment"></i>
                    <span>kakaopay</span>
                </div>
            </div>
            <div class="pay-body">
                <div class="pay-info">
                    <div class="info-row">
                        <span class="info-label">가맹점명</span>
                        <span class="info-value">스마트 주차 플랫폼</span>
                    </div>
                    <div class="info-row">
                        <span class="info-label">상품명</span>
                        <span class="info-value">{lot_name}</span>
                    </div>
                    <div class="info-row">
                        <span class="info-label">결제금액</span>
                        <span class="info-value" style="color: #ef4444; font-size: 16px;">{int(amount):,}원</span>
                    </div>
                </div>
                <div class="qr-section">
                    <div class="qr-box">
                        <img src="https://api.qrserver.com/v1/create-qr-code/?size=150x150&data={urllib.parse.quote(approval_url + '&pg_token=mock_pg_token')}" class="qr-image" alt="QR Code">
                    </div>
                    <p class="qr-text">카카오톡 앱으로 QR 코드를 스캔하거나<br>아래 버튼을 눌러 결제를 완료하세요.</p>
                </div>
                <button class="btn-pay-action" onclick="location.href='{approval_url}&pg_token=mock_pg_token'">
                    <i class="fa-solid fa-check"></i>
                    <span>결제 완료</span>
                </button>
                <button class="btn-cancel" onclick="location.href='{cancel_url}'">
                    <span>결제 취소</span>
                </button>
            </div>
        </div>
    </body>
    </html>
    """
    return html

@app.route('/api/payment/approve')
def payment_approve():
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <title>결제 완료</title>
        <script>
            if (window.opener) {
                window.opener.postMessage({ status: "success" }, "*");
            }
            window.close();
        </script>
    </head>
    <body>
        <div style="text-align: center; margin-top: 50px; font-family: sans-serif;">
            <h2>결제 승인이 완료되었습니다.</h2>
            <p>창이 자동으로 닫히지 않으면 <a href="#" onclick="window.close()">여기</a>를 클릭하세요.</p>
        </div>
    </body>
    </html>
    """

@app.route('/api/payment/cancel')
def payment_cancel():
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <title>결제 취소</title>
        <script>
            if (window.opener) {
                window.opener.postMessage({ status: "cancel" }, "*");
            }
            window.close();
        </script>
    </head>
    <body>
        <div style="text-align: center; margin-top: 50px; font-family: sans-serif;">
            <h2>결제가 취소되었습니다.</h2>
            <p>창이 자동으로 닫히지 않으면 <a href="#" onclick="window.close()">여기</a>를 클릭하세요.</p>
        </div>
    </body>
    </html>
    """

@app.route('/api/payment/fail')
def payment_fail():
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <title>결제 실패</title>
        <script>
            if (window.opener) {
                window.opener.postMessage({ status: "fail" }, "*");
            }
            window.close();
        </script>
    </head>
    <body>
        <div style="text-align: center; margin-top: 50px; font-family: sans-serif;">
            <h2>결제에 실패하였습니다.</h2>
            <p>창이 자동으로 닫히지 않으면 <a href="#" onclick="window.close()">여기</a>를 클릭하세요.</p>
        </div>
    </body>
    </html>
    """

if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5000, debug=True)

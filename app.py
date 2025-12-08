import os
import subprocess
import time
import re
import sys

# 1. 필수 라이브러리 설치
print("⚙️ 시스템 설정 중... (약 5초)")
os.system("pip install streamlit pandas -q")

# 클라우드플레어 설치 확인
if not os.path.exists("cloudflared"):
    os.system("wget -q -O cloudflared https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64")
    os.system("chmod +x cloudflared")

# 2. 앱 코드
app_code = """
import streamlit as st

# --- 1. 설정 및 스타일 ---
st.set_page_config(page_title="제주 건축 가능여부 판독기", page_icon="🍊", layout="wide")

st.markdown(\"""
<style>
    .stApp { background-color: #f8f9fa; }
    .main-title { font-size: 2.2rem; font-weight: 800; color: #1e293b; text-align: center; margin-bottom: 0.5rem; word-break: keep-all; }
    .sub-title { font-size: 1.1rem; color: #64748b; text-align: center; margin-bottom: 1rem; }
    
    .youtube-box {
        background-color: #000; padding: 10px; border-radius: 15px; margin-bottom: 20px; text-align: center;
        box-shadow: 0 4px 10px rgba(0,0,0,0.2);
    }
    .youtube-label { color: white; font-weight: bold; margin-bottom: 10px; display: block; }
    
    .css-card { background-color: white; padding: 25px; border-radius: 15px; box-shadow: 0 4px 6px rgba(0,0,0,0.05); margin-bottom: 20px; border: 1px solid #e9ecef; }
    .section-title { font-size: 1.3rem; font-weight: 800; color: #343a40; margin-bottom: 15px; border-bottom: 2px solid #f1f3f5; padding-bottom: 10px; }
    
    a.eum-btn {
        display: block; width: 100%; padding: 12px; background-color: #2563eb; color: white !important; 
        text-align: center; border-radius: 8px; text-decoration: none; font-weight: bold; margin-bottom: 10px;
    }
    
    .result-box-success { background-color: #ecfdf5; border: 2px solid #10b981; border-radius: 10px; padding: 20px; text-align: center; margin-top: 20px; }
    .result-box-fail { background-color: #fef2f2; border: 2px solid #ef4444; border-radius: 10px; padding: 20px; text-align: center; margin-top: 20px; }
    
    .guide-msg {
        background-color: #fff7ed; color: #c2410c; padding: 10px; border-radius: 8px; 
        text-align: center; font-weight: bold; margin-bottom: 15px; border: 1px solid #ffedd5;
    }
</style>
\""", unsafe_allow_html=True)

# --- 상단 헤더 ---
st.markdown('<div class="main-title">🍊 제주 건축 가능여부 판독기</div>', unsafe_allow_html=True)
st.markdown('<div class="sub-title">"내 땅에 내가 원하는 건물을 지을 수 있을까?"</div>', unsafe_allow_html=True)

# [수정] 유튜브 영상 직접 삽입 (팝업 차단 우회 효과)
# 여기에 원하는 유튜브 영상 주소를 넣으세요 (지금은 예시 영상)
YOUTUBE_URL = "https://youtu.be/2ygo1dhMHr8?si=ONBIv1x_U2aHY0CZ" 

with st.expander("📺 '생각하는 건축' 최신 영상 보기 (클릭해서 열기/닫기)", expanded=True):
    st.video(YOUTUBE_URL)
    st.markdown('<div style="text-align:center;"><a href="https://www.youtube.com/@제주건축1번지" target="_blank" style="color:#cc0000; font-weight:bold; text-decoration:none;">👉 생각하는 건축 유튜브 채널 바로가기 (구독하기)</a></div>', unsafe_allow_html=True)


# --- 데이터 정의 ---
JEJU_ZONES = {
    "제1종전용주거지역": {"bcr": 50, "far": 100}, "제2종전용주거지역": {"bcr": 50, "far": 150},
    "제1종일반주거지역": {"bcr": 60, "far": 200}, "제2종일반주거지역": {"bcr": 60, "far": 250},
    "자연녹지지역": {"bcr": 20, "far": 80}, "생산녹지지역": {"bcr": 20, "far": 60},
    "보전녹지지역": {"bcr": 20, "far": 60}, "계획관리지역": {"bcr": 40, "far": 100},
    "생산관리지역": {"bcr": 20, "far": 80}, "보전관리지역": {"bcr": 20, "far": 80},
    "농림지역": {"bcr": 20, "far": 50}, "일반상업지역": {"bcr": 80, "far": 1000},
}
JEJU_DISTRICTS = ["해당없음", "자연취락지구", "특화경관지구", "고도지구"]

BUILDING_TYPES = {
    "단독주택": {"icon": "🏠"}, "다세대주택": {"icon": "🏢"}, "제1종근생": {"icon": "🏪"}, 
    "제2종근생": {"icon": "🎤"}, "일반음식점": {"icon": "🍽️"}, "업무시설": {"icon": "💼"}, 
    "숙박시설": {"icon": "🏨"}, "공장/창고": {"icon": "🏭"}
}

PERMISSIONS = {
    "제1종전용주거지역": ["단독주택", "다세대주택", "제1종근생"],
    "제2종전용주거지역": ["단독주택", "다세대주택", "제1종근생"],
    "제1종일반주거지역": ["단독주택", "다세대주택", "제1종근생", "제2종근생", "일반음식점", "공장/창고"], 
    "제2종일반주거지역": ["단독주택", "다세대주택", "제1종근생", "제2종근생", "일반음식점", "업무시설", "공장/창고"], 
    "자연녹지지역": ["단독주택", "다세대주택", "제1종근생", "제2종근생", "일반음식점", "공장/창고"], 
    "계획관리지역": ["단독주택", "다세대주택", "제1종근생", "제2종근생", "일반음식점", "숙박시설", "공장/창고"], 
    "생산녹지지역": ["단독주택", "제1종근생", "제2종근생", "공장/창고"],
    "보전녹지지역": ["단독주택", "제1종근생", "공장/창고"],
    "생산관리지역": ["단독주택", "제1종근생", "제2종근생", "공장/창고"],
    "보전관리지역": ["단독주택", "제1종근생", "공장/창고"],
    "농림지역": ["단독주택", "제1종근생", "공장/창고"],
    "일반상업지역": list(BUILDING_TYPES.keys())
}

# --- 메인 로직 ---

col_input, col_result = st.columns([1, 1])

# [왼쪽: 입력창]
with col_input:
    st.markdown('<div class="css-card" style="height: 100%;">', unsafe_allow_html=True)
    st.markdown('<div class="section-title">1. 내 땅 정보 입력</div>', unsafe_allow_html=True)
    st.markdown('<div class="guide-msg">📢 토지이음 사이트에서 본인 토지 검색 후<br>아래 칸에 내용을 기입해 주세요!</div>', unsafe_allow_html=True)
    st.markdown('<a href="http://www.eum.go.kr/web/am/amMain.jsp" target="_blank" class="eum-btn">🔎 토지이음 열기 (클릭)</a>', unsafe_allow_html=True)
    
    st.text_input("주소 (기록용)", placeholder="예: 애월읍 유수암리 1234")
    sel_zone = st.selectbox("용도지역 (토지이음 확인)", list(JEJU_ZONES.keys()), index=4)
    sel_district = st.selectbox("용도지구 (취락지구 등)", JEJU_DISTRICTS, index=0)
    sel_area = st.number_input("대지면적 (㎡)", value=330.0, step=10.0)
    st.markdown(f"<div style='text-align:right; color:#666;'>= {sel_area/3.3058:.1f} 평</div>", unsafe_allow_html=True)
    
    st.markdown("---")
    st.markdown('<div class="section-title">2. 짓고 싶은 건물 선택</div>', unsafe_allow_html=True)
    
    if 'usage' not in st.session_state: st.session_state['usage'] = "단독주택"
    allowed_list = PERMISSIONS.get(sel_zone, [])
    
    cols = st.columns(4)
    for i, (key, info) in enumerate(BUILDING_TYPES.items()):
        with cols[i % 4]:
            is_allowed = key in allowed_list
            if is_allowed:
                btn_type = "primary" if st.session_state['usage'] == key else "secondary"
                if st.button(f"{info['icon']} {key}", key=f"btn_{i}", type=btn_type, use_container_width=True):
                    st.session_state['usage'] = key
            else:
                st.button(f"🚫 {key}", key=f"btn_{i}", disabled=True, use_container_width=True)
    
    if st.session_state['usage'] not in allowed_list:
        st.warning(f"⚠️ 선택하신 '{sel_zone}'에서는 '{st.session_state['usage']}' 건축이 제한됩니다.")
    st.markdown('</div>', unsafe_allow_html=True)

# [오른쪽: 결과창]
with col_result:
    st.markdown('<div class="css-card" style="height: 100%;">', unsafe_allow_html=True)
    st.markdown('<div class="section-title">3. 판독 결과</div>', unsafe_allow_html=True)

    base_rule = JEJU_ZONES.get(sel_zone, {"bcr": 20, "far": 80})
    final_bcr = base_rule['bcr']
    final_far = base_rule['far']

    if sel_district == "자연취락지구" and ("녹지" in sel_zone or "관리" in sel_zone or "농림" in sel_zone):
        final_bcr = 50
        final_far = 100
        st.info("✨ **자연취락지구 혜택 적용!** (건폐율 20% → 50% 상향)")

    st.write("🏗️ **건축 규모 설정**")
    floors = st.radio("층수", [1, 2, 3, 4], horizontal=True)
    max_floor_area = sel_area * (final_bcr / 100)
    user_floor_area = st.slider(f"1층 바닥 면적 (최대 {max_floor_area:.0f}㎡)", 0.0, max_floor_area*1.1, max_floor_area*0.8)

    cur_bcr = (user_floor_area / sel_area) * 100 if sel_area > 0 else 0
    cur_far = (user_floor_area * floors / sel_area) * 100 if sel_area > 0 else 0
    total_area = user_floor_area * floors

    c1, c2 = st.columns(2)
    c1.metric("건폐율 (넓이)", f"{cur_bcr:.1f}%", f"한도 {final_bcr}%")
    c2.metric("용적률 (부피)", f"{cur_far:.1f}%", f"한도 {final_far}%")

    if cur_bcr <= final_bcr and cur_far <= final_far:
        st.markdown(f\"""
        <div class="result-box-success">
            <h2 style="color:#047857; margin:0;">⭕ 건축 가능</h2>
            <div style="font-size:1.1rem; margin-top:10px; font-weight:bold; color:#333;">
                예상 연면적: {total_area:,.0f}㎡ ({total_area/3.3058:.1f}평)
            </div>
        </div>
        \""", unsafe_allow_html=True)
    else:
        st.markdown(f\"""
        <div class="result-box-fail">
            <h2 style="color:#b91c1c; margin:0;">❌ 건축 불가 (초과)</h2>
            <p style="margin-top:10px; color:#333;">법적 한도를 넘었습니다. 면적이나 층수를 줄이세요.</p>
        </div>
        \""", unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)

# 하단 푸터
st.markdown(\"""
<div style="margin-top:20px; text-align:center; padding:20px; background:#fff7ed; border-radius:10px;">
    <strong>더 자세한 내용이 궁금하신가요?</strong><br><br>
    <a href="https://www.youtube.com/@제주건축1번지" target="_blank" 
       style="background-color:red; color:white; padding:10px 20px; text-decoration:none; border-radius:5px; font-weight:bold;">
       📺 생각하는 건축 유튜브 채널 방문하기
    </a>
</div>
\""", unsafe_allow_html=True)
"""

with open("app.py", "w", encoding='utf-8') as f:
    f.write(app_code)

print("🚀 V13.1 (유튜브 영상 탑재 버전) 실행 중...")
subprocess.Popen(["streamlit", "run", "app.py", "--server.port", "8501"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(3)
p = subprocess.Popen(["./cloudflared", "tunnel", "--url", "http://localhost:8501"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)

end_time = time.time() + 30
found = False
while time.time() < end_time:
    line = p.stderr.readline().decode('utf-8')
    if "trycloudflare.com" in line:
        url = re.search(r'https://[a-zA-Z0-9-]+\.trycloudflare\.com', line)
        if url:
            print(f"\n🎉 [성공] 아래 링크를 클릭하세요!\n👉 {url.group(0)}\n")
            found = True
            break

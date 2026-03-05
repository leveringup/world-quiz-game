import streamlit as st
import json
import random
import folium
from streamlit_folium import st_folium
from shapely.geometry import shape, Point

# --- 1. ตั้งค่าหน้าเว็บ ---
st.set_page_config(page_title="World Quiz Web Game", layout="wide")

# --- 2. โหลดข้อมูล (Caching) ---
@st.cache_data
def load_game_data():
    try:
        with open('world_data.json', 'r', encoding='utf-8') as f:
            all_quizzes = json.load(f)
        with open('countries.geojson', 'r', encoding='utf-8') as f:
            countries_geojson = json.load(f)
        return all_quizzes, countries_geojson
    except Exception as e:
        st.error(f"❌ โหลดไฟล์ไม่สำเร็จ: {e}")
        return None, None

all_quizzes, countries_geojson = load_game_data()

# --- 3. จัดการ State (ความจำของเกม) ---
if 'score' not in st.session_state:
    st.session_state.score = 0
if 'mastered_countries' not in st.session_state:
    st.session_state.mastered_countries = []
if 'continent_idx' not in st.session_state:
    st.session_state.continent_idx = 0
if 'current_quiz' not in st.session_state:
    st.session_state.current_quiz = None
if 'feedback_msg' not in st.session_state:
    st.session_state.feedback_msg = ""
if 'win_banner' not in st.session_state:
    st.session_state.win_banner = ""
if 'player_location' not in st.session_state:
    st.session_state.player_location = [20, 0] # พิกัดเริ่มต้นตัวละคร

continents_order = ["South America", "Oceania", "North America", "Europe", "Asia", "Africa"]

# ฟังก์ชันเลือกโจทย์ (Logic เดิมจาก Notebook)
def set_next_quiz():
    idx = st.session_state.continent_idx
    if idx >= len(continents_order):
        st.session_state.continent_idx = 0
        idx = 0
    
    current_continent = continents_order[idx]
    available = [q for q in all_quizzes if q.get('continent') == current_continent 
                 and q['country'] not in st.session_state.mastered_countries]
    
    if not available:
        if st.session_state.continent_idx < len(continents_order) - 1:
            st.session_state.continent_idx += 1
            set_next_quiz()
        else:
            st.session_state.continent_idx = 0
            st.session_state.mastered_countries.clear()
            set_next_quiz()
    else:
        st.session_state.current_quiz = random.choice(available)

if st.session_state.current_quiz is None:
    set_next_quiz()

# --- 4. ฟังก์ชันหน้าจอ WIN (โทนชมพูพาสเทลของคุณ) ---
def get_win_html(country_name):
    return f"""
    <div style="background: rgba(255, 182, 193, 0.9); padding: 15px; border-radius: 20px; 
                text-align: center; color: white; border: 3px solid #FFB7B2; box-shadow: 2px 2px 10px rgba(0,0,0,0.1);
                font-family: 'Tahoma', sans-serif; margin-bottom: 15px;">
        <h2 style="margin:0;">✨ เก่งมากค่ะ! ✨</h2>
        <p style="font-size: 14px;">ถึง <b>{country_name}</b> แล้วนะ!</p>
        <p style="font-size: 18px; font-weight: bold; margin:0;">+10 คะแนน 🎀</p>
    </div>
    """

# --- 5. แสดงผลหน้าเว็บ ---
st.title("🌍 เกมทายประเทศทั่วโลก")

col1, col2 = st.columns([3, 1])

with col2:
    st.metric("คะแนนสะสม", st.session_state.score)
    st.subheader(f"📍 ด่าน: {st.session_state.current_quiz['continent']}")
    st.info(f"🧩 **โจทย์:** {st.session_state.current_quiz['hint']}")
    
    if st.session_state.win_banner:
        st.markdown(st.session_state.win_banner, unsafe_allow_html=True)
    
    if st.session_state.feedback_msg:
        st.warning(st.session_state.feedback_msg)
    
    if st.button("ข้ามคำถาม"):
        st.session_state.win_banner = ""
        st.session_state.feedback_msg = "เปลี่ยนโจทย์แล้วจ้า!"
        set_next_quiz()
        st.rerun()

with col1:
    # สร้างแผนที่
    m = folium.Map(
        location=st.session_state.player_location, 
        zoom_start=3, 
        tiles="CartoDB positron"
    )
    
    # เพิ่มตัวละคร (Custom Icon)
    char_icon = folium.CustomIcon(
        'https://s-media-cache-ak0.pinimg.com/originals/d9/81/bf/d981bfc4892112521efb88e880f86e20.png',
        icon_size=(50, 50),
        icon_anchor=(25, 50)
    )
    folium.Marker(
        location=st.session_state.player_location,
        icon=char_icon
    ).add_to(m)
    
    # ดักจับการคลิก
    map_data = st_folium(m, width="100%", height=600, key="game_map")

    if map_data and map_data.get("last_clicked"):
        click_lat = map_data["last_clicked"]["lat"]
        click_lon = map_data["last_clicked"]["lng"]
        
        # อัปเดตตำแหน่งตัวละครทันที
        st.session_state.player_location = [click_lat, click_lon]
        
        # --- Logic ตรวจสอบคำตอบ (Buffer System) ---
        p = Point(click_lon, click_lat)
        p_buffer = p.buffer(0.2)
        
        target_feature = None
        is_correct = False
        found_country = "ท้องทะเล"

        for feature in countries_geojson['features']:
            poly = shape(feature['geometry'])
            if poly.contains(p) or poly.intersects(p_buffer):
                target_feature = feature
                props = feature['properties']
                found_country = props.get('name', 'Unknown')
                
                # เช็คชื่อแบบยืดหยุ่น (Flexible Match)
                quiz_name = st.session_state.current_quiz['country'].lower()
                map_names = [found_country.lower(), props.get('name_long', '').lower()]
                
                if any(quiz_name in n or n in quiz_name for n in map_names):
                    is_correct = True
                break
        
        if is_correct:
            st.session_state.score += 10
            st.session_state.mastered_countries.append(st.session_state.current_quiz['country'])
            st.session_state.win_banner = get_win_html(st.session_state.current_quiz['country'])
            st.session_state.feedback_msg = ""
            set_next_quiz()
            st.balloons()
            st.rerun()
        else:
            # ระบบคำใบ้ 4 ทิศ
            st.session_state.win_banner = ""
            if found_country == "ท้องทะเล":
                st.session_state.feedback_msg = "🌊 ตกน้ำป๋อมแป๋ม! จิ้มให้โดนแผ่นดินนะ"
            else:
                d_lat = st.session_state.current_quiz['lat'] - click_lat
                d_lon = st.session_state.current_quiz['lon'] - click_lon
                
                if abs(d_lat) > abs(d_lon):
                    hint = "ขยับขึ้นเหนือ (บน) อีกนิด" if d_lat > 0 else "ลงใต้ (ล่าง) หน่อย มั่วแล้ว"
                else:
                    hint = "ไปทางขวา (ตะวันออก) หน่อย" if d_lon > 0 else "เลี้ยวซ้าย (ตะวันตก) ด่วนๆ"
                
                st.session_state.feedback_msg = f"❌ ผิด! นั่นคือ {found_country} \n💡 ใบ้ให้: {hint}"
            st.rerun()
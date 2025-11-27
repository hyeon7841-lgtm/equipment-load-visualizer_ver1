# equipment_load_visualizer.py (Drag & Drop version)
# Streamlit app with draggable equipment rectangles, rotation, and PNG export.
# Requirements:
#   pip install streamlit numpy matplotlib scipy pandas streamlit-dragrect
# Run:
#   streamlit run equipment_load_visualizer.py

import streamlit as st
import numpy as np
import matplotlib.pyplot as plt
from scipy.ndimage import gaussian_filter
import pandas as pd
from streamlit_dragrect import draw_rects
import io

st.set_page_config(page_title="Equipment Load Visualizer", layout="wide")

st.title("장비 하중 분포 시각화 — 드래그 앤 드롭 버전")
st.markdown(
    "장비를 시각적으로 배치(드래그)하고 회전(90°)할 수 있으며,
"
    "배치된 위치에 따른 하중 분포를 실시간 등고선/히트맵으로 확인할 수 있습니다.
"
)

# --- Global settings ---
st.sidebar.header("면적 설정 (mm)")
area_w = st.sidebar.number_input("가로(폭) [mm]", value=3100, step=100)
area_h = st.sidebar.number_input("세로(높이) [mm]", value=2050, step=50)

st.sidebar.header("그리드 & 시각화")
grid_x = st.sidebar.slider("Grid resolution (x)", 50, 800, 300)
grid_y = st.sidebar.slider("Grid resolution (y)", 50, 800, 200)
smooth_sigma = st.sidebar.slider("Smoothness (Gaussian sigma)", 0.0, 50.0, 6.0)

# --- Equipment manager ---
# Auto placement button
import random
st.sidebar.subheader("자동 배치 옵션")
if st.sidebar.button("장비 자동 배치 (무충돌 랜덤)"):
    placed = []
    for eq in st.session_state.equipments:
        for _ in range(3000):  # attempt random placement
            rx = random.uniform(0, area_w - eq['w'])
            ry = random.uniform(0, area_h - eq['h'])
            rect = (rx, ry, rx + eq['w'], ry + eq['h'])
            collision = False
            for p in placed:
                if not (rect[2] < p[0] or rect[0] > p[2] or rect[3] < p[1] or rect[1] > p[3]):
                    collision = True
                    break
            if not collision:
                eq['x'], eq['y'] = rx, ry
                placed.append(rect)
                break

st.sidebar.header("장비 추가")
with st.sidebar.form("add_equipment", clear_on_submit=True):
    label = st.text_input("이름/라벨", "장비")
    w = st.number_input("장비 폭 [mm]", value=500, min_value=1)
    h = st.number_input("장비 높이 [mm]", value=400, min_value=1)
    weight = st.number_input("무게 [kg]", value=50.0, step=1.0)
    submitted = st.form_submit_button("추가")

# session_state for equipments
if "equipments" not in st.session_state:
    st.session_state.equipments = []

# add equipment
if submitted:
    st.session_state.equipments.append({
        "label": label,
        "w": float(w),
        "h": float(h),
        "weight": float(weight),
        "x": 0.0,
        "y": 0.0,
        "rot": 0   # rotation state: 0 or 90 degrees
    })

# rotation/clear
st.sidebar.header("장비 목록")
for i, eq in enumerate(st.session_state.equipments):
    col1, col2 = st.sidebar.columns([2,1])
    col1.write(f"**#{i+1} — {eq['label']}** ({eq['w']}×{eq['h']}mm, {eq['weight']}kg)")
    if col2.button("90°회전", key=f"rot_{i}"):
        eq['w'], eq['h'] = eq['h'], eq['w']
        eq['rot'] = 1 - eq['rot']

if st.sidebar.button("전체 삭제"):
    st.session_state.equipments = []

# --- Drag & Drop UI ---
st.header("장비 배치 (Drag & Drop)")

# convert equipments to rectangles for drag widget
rect_items = []
for eq in st.session_state.equipments:
    rect_items.append({
        "name": eq["label"],
        "x": eq["x"],
        "y": eq["y"],
        "w": eq["w"],
        "h": eq["h"],
    })

result_rects = draw_rects(
    rect_items,
    width=area_w,
    height=area_h,
    canvas_color="#222222",
    stroke_color="#00FFAA",
    fill_color="#00FFAA33",
)

# update positions
for i, r in enumerate(result_rects):
    st.session_state.equipments[i]["x"] = r["x"]
    st.session_state.equipments[i]["y"] = r["y"]

# --- Load map computation ---
st.header("하중 분포 (Heatmap + Contour)")

xs = np.linspace(0, area_w, grid_x)
ys = np.linspace(0, area_h, grid_y)
xv, yv = np.meshgrid(xs, ys)
load = np.zeros_like(xv)

for eq in st.session_state.equipments:
    x0, y0 = eq['x'], eq['y']
    x1, y1 = x0 + eq['w'], y0 + eq['h']
    inside = (xv >= x0) & (xv <= x1) & (yv >= y0) & (yv <= y1)
    n_inside = inside.sum()
    if n_inside > 0:
        load += inside * (eq['weight'] / n_inside)

load_smoothed = gaussian_filter(load, sigma=smooth_sigma) if smooth_sigma > 0 else load

fig, ax = plt.subplots(figsize=(8,6))
im = ax.imshow(load_smoothed, origin='lower', extent=[0,area_w,0,area_h], aspect='auto')
try:
    cs = ax.contour(xs, ys, load_smoothed, 8, linewidths=1)
    ax.clabel(cs, inline=True, fontsize=8)
except:
    pass

# draw rectangles
for eq in st.session_state.equipments:
    r = plt.Rectangle((eq['x'], eq['y']), eq['w'], eq['h'], fill=False, edgecolor='white')
    ax.add_patch(r)
    ax.text(eq['x']+5, eq['y']+5, f"{eq['label']}
{eq['weight']}kg", color='white', fontsize=7)

ax.set_xlabel("X (mm)")
ax.set_ylabel("Y (mm)")
fig.colorbar(im, ax=ax, label="kg per grid cell (smoothed)")

st.pyplot(fig)

# PNG Export
st.subheader("PNG로 저장")
buffer = io.BytesIO()
fig.savefig(buffer, format="png", dpi=200)
st.download_button(
    label="하중분포 PNG 다운로드",
    data=buffer.getvalue(),
    file_name="load_distribution.png",
    mime="image/png"
)

# Table
st.subheader("장비 테이블")
if len(st.session_state.equipments) > 0:
    df = pd.DataFrame(st.session_state.equipments)
    st.dataframe(df)
    csv = df.to_csv(index=False).encode('utf-8')
    st.download_button("CSV 다운로드", csv, "equipments.csv", "text/csv")

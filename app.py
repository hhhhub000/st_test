import streamlit as st
import pandas as pd
import pydeck as pdk
import numpy as np

# ページ設定
st.set_page_config(page_title="観光者数の地図表示", layout="wide")

# タイトル
st.title("2024年 地区ごとの観光者数")

# データ読み込み
@st.cache_data
def load_data():
    # 観光者数データの読み込み（Shift_JIS）
    df_tourism = pd.read_csv('city2024.csv', encoding='shift_jis')
    # 座標データの読み込み（Shift_JIS）
    df_latlon = pd.read_csv('city_latlon.csv', encoding='shift_jis')
    
    # 列名を確認して標準化（文字化け対策）
    # city2024.csv: ['年', '月', '地域区分', 'データ区分', '都道府県コード', '都道府県名', '地区コード', '地区名称', '人数']
    # city_latlon.csv: ['都道府県名', '市区町村名', '地区コード', '緯度', '経度']
    
    tourism_cols = df_tourism.columns.tolist()
    latlon_cols = df_latlon.columns.tolist()
    
    # 位置でアクセスして列名を標準化
    df_tourism.columns = ['年', '月', '地域区分', 'データ区分', '都道府県コード', '都道府県名', '地区コード', '地区名称', '人数']
    df_latlon.columns = ['都道府県名', '市区町村名', '地区コード', '緯度', '経度']
    
    return df_tourism, df_latlon

# データロード
df_tourism, df_latlon = load_data()

# 月選択ボタン（1～12月）
st.subheader("表示する月を選択してください")
cols = st.columns(12)
selected_month = None

for i in range(12):
    with cols[i]:
        if st.button(f"{i+1}月", key=f"month_{i+1}", use_container_width=True):
            selected_month = i + 1

# セッション状態で選択月を保持
if 'selected_month' not in st.session_state:
    st.session_state.selected_month = 1

if selected_month is not None:
    st.session_state.selected_month = selected_month

# 現在選択されている月を表示
st.markdown(f"### 現在の表示: **{st.session_state.selected_month}月**")

# 選択された月のデータをフィルタリング
df_month = df_tourism[df_tourism['月'] == st.session_state.selected_month].copy()

# 地区コードでマージして座標情報を追加
df_merged = pd.merge(
    df_month,
    df_latlon,
    on='地区コード',
    how='left'
)

# 必要なカラムのみ抽出し、NaNを除去
df_map = df_merged[['地区名称', '緯度', '経度', '人数']].dropna()

# 人数を正規化して色とサイズを決定（対数スケールを使用）
if len(df_map) > 0:
    # 最小値が0の場合を考慮
    df_map['人数_log'] = df_map['人数'].apply(lambda x: 0 if x <= 0 else np.log10(x + 1))
    max_log = df_map['人数_log'].max()
    min_log = df_map['人数_log'].min()
    
    if max_log > min_log:
        df_map['normalized'] = (df_map['人数_log'] - min_log) / (max_log - min_log)
    else:
        df_map['normalized'] = 0.5
    
    # サイズと色の設定
    df_map['radius'] = 1000 + df_map['normalized'] * 9000  # 1000～10000
    df_map['color_r'] = (255 * df_map['normalized']).astype(int)
    df_map['color_g'] = (100 * (1 - df_map['normalized'])).astype(int)
    df_map['color_b'] = 50

    # 統計情報を表示
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("総観光者数", f"{df_map['人数'].sum():,}人")
    with col2:
        st.metric("最大", f"{df_map['人数'].max():,}人")
    with col3:
        st.metric("地区数", f"{len(df_map)}地区")

    # PyDeckで地図を作成
    view_state = pdk.ViewState(
        latitude=df_map['緯度'].mean(),
        longitude=df_map['経度'].mean(),
        zoom=5,
        pitch=0
    )

    layer = pdk.Layer(
        'ScatterplotLayer',
        df_map,
        get_position='[経度, 緯度]',
        get_radius='radius',
        get_fill_color='[color_r, color_g, color_b, 180]',
        pickable=True,
        auto_highlight=True
    )

    # ツールチップ
    tooltip = {
        "html": "<b>{地区名称}</b><br/>観光者数: {人数:,}人",
        "style": {
            "backgroundColor": "steelblue",
            "color": "white"
        }
    }

    # 地図表示
    st.pydeck_chart(pdk.Deck(
        layers=[layer],
        initial_view_state=view_state,
        tooltip=tooltip,
        map_provider="carto",  # 地図プロバイダー（cartoは無料で使用可能）
        map_style="road",      # 地図スタイル（road=道路地図）
    ))

    # データテーブル表示（上位20地区）
    st.subheader(f"{st.session_state.selected_month}月の観光者数トップ20")
    top_20 = df_map.nlargest(20, '人数')[['地区名称', '人数']].reset_index(drop=True)
    top_20.index = top_20.index + 1
    top_20['人数'] = top_20['人数'].apply(lambda x: f"{x:,}")
    st.dataframe(top_20, use_container_width=True)

else:
    st.warning("選択された月のデータが見つかりません。")

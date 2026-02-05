import streamlit as st
import json
from datetime import datetime, timedelta
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import yfinance as yf

# ===== CONFIGURACIÓN DE PÁGINA =====
st.set_page_config(
    page_title="Dashboard Financiero Pro",
    page_icon="💰",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ===== CSS GLOBAL =====
st.markdown("""
    <style>
    /* Fondo general */
    .main {
        background-color: #f5f7fa;
    }

    /* ===== MÉTRICAS ===== */
    [data-testid="metric-container"] {
        background-color: white !important;
        padding: 18px !important;
        border-radius: 12px !important;
        box-shadow: 0 2px 8px rgba(0,0,0,0.08) !important;
        border-top: 4px solid #1f77b4 !important;
    }
    [data-testid="metric-container"] label {
        color: #5a6a7a !important;
        font-size: 13px !important;
        font-weight: 600 !important;
        text-transform: uppercase !important;
        letter-spacing: 0.5px !important;
    }
    [data-testid="metric-container"] [data-testid="metric-value"] {
        color: #1a1a2e !important;
        font-size: 26px !important;
        font-weight: 700 !important;
    }
    [data-testid="metric-container"] [data-testid="metric-delta"] {
        font-size: 13px !important;
        font-weight: 600 !important;
    }

    /* ===== TÍTULOS ===== */
    h1 {
        color: #1f77b4;
        font-family: 'Arial Black', sans-serif;
    }

    /* ===== TABS ===== */
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
    }
    .stTabs [data-baseweb="tab"] {
        background-color: white;
        border-radius: 8px;
        padding: 10px 20px;
        color: #5a6a7a !important;
        font-weight: 600 !important;
    }
    .stTabs [data-baseweb="tab"][aria-selected="true"] {
        background-color: #1f77b4 !important;
        color: white !important;
    }
    </style>
""", unsafe_allow_html=True)


# ===================================================================
# MÓDULO 1: FUNCIONES DE DATOS PERSONALES (gestor financiero)
# ===================================================================

def cargar_datos():
    try:
        with open('finanzas.json', 'r', encoding='utf-8') as archivo:
            datos = json.load(archivo)
            return datos['gastos'], datos['ingresos']
    except FileNotFoundError:
        return [], []

def guardar_datos(gastos, ingresos):
    datos = {
        'gastos': gastos,
        'ingresos': ingresos,
        'ultima_actualizacion': datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }
    with open('finanzas.json', 'w', encoding='utf-8') as archivo:
        json.dump(datos, archivo, indent=4, ensure_ascii=False)

def exportar_a_excel(gastos, ingresos):
    with pd.ExcelWriter('reporte_financiero.xlsx', engine='openpyxl') as writer:
        if gastos:
            pd.DataFrame(gastos).to_excel(writer, sheet_name='Gastos', index=False)
        if ingresos:
            pd.DataFrame(ingresos).to_excel(writer, sheet_name='Ingresos', index=False)
        total_ing = sum([i['cantidad'] for i in ingresos])
        total_gas = sum([g['cantidad'] for g in gastos])
        resumen = {
            'Concepto': ['Total Ingresos', 'Total Gastos', 'Balance', 'Tasa Ahorro %'],
            'Valor': [
                total_ing, total_gas,
                total_ing - total_gas,
                ((total_ing - total_gas) / total_ing * 100) if total_ing else 0
            ]
        }
        pd.DataFrame(resumen).to_excel(writer, sheet_name='Resumen', index=False)

def filtrar_por_fecha(datos, fecha_inicio, fecha_fin):
    datos_filtrados = []
    for item in datos:
        fecha_item = datetime.strptime(item['fecha'], "%Y-%m-%d")
        if fecha_inicio <= fecha_item <= fecha_fin:
            datos_filtrados.append(item)
    return datos_filtrados


# ===================================================================
# MÓDULO 2: FUNCIONES DE APIs EXTERNAS (bolsa y criptos)
# ===================================================================

# Activos disponibles
ACCIONES = {
    'AAPL': 'Apple',
    'GOOGL': 'Google',
    'MSFT': 'Microsoft',
    'AMZN': 'Amazon',
    'TSLA': 'Tesla',
    'NVDA': 'NVIDIA',
    'META': 'Meta',
    'JPM': 'JPMorgan'
}

CRYPTOS = {
    'BTC-USD': 'Bitcoin',
    'ETH-USD': 'Ethereum',
    'BNB-USD': 'Binance Coin',
    'SOL-USD': 'Solana',
    'ADA-USD': 'Cardano',
    'XRP-USD': 'XRP'
}

DIVISAS = {
    'EURUSD=X': 'EUR → USD',
    'GBPUSD=X': 'GBP → USD',
    'USDEUR=X': 'USD → EUR',
    'USDGBP=X': 'USD → GBP',
    'USDJPY=X': 'USD → JPY'
}

@st.cache_data(ttl=300)  # Cache de 5 minutos para no hacer peticiones constantemente
def obtener_precio(simbolo):
    """Obtiene el precio actual de un activo"""
    try:
        ticker = yf.Ticker(simbolo)
        info = ticker.info
        precio = info.get('regularMarketPrice', None)
        if precio is None:
            precio = info.get('previousClose', None)
        apertura = info.get('regularMarketOpen', info.get('previousClose', 0))
        cambio = precio - apertura if precio and apertura else 0
        cambio_pct = (cambio / apertura * 100) if apertura else 0

        return {
            'simbolo': simbolo,
            'nombre': info.get('shortName', simbolo),
            'precio': precio,
            'apertura': apertura,
            'maximo': info.get('dayHigh', precio),
            'minimo': info.get('dayLow', precio),
            'cambio': cambio,
            'cambio_pct': cambio_pct,
            'market_cap': info.get('marketCap', 0)
        }
    except Exception as e:
        return None

@st.cache_data(ttl=600)  # Cache de 10 minutos para históricos
def obtener_historico(simbolo, periodo='6mo'):
    """Obtiene datos históricos de un activo"""
    try:
        ticker = yf.Ticker(simbolo)
        hist = ticker.history(period=periodo)
        if hist.empty:
            return None
        # Resetear el índice para que la fecha sea una columna normal
        hist = hist.reset_index()
        hist['Date'] = hist['Date'].dt.strftime('%Y-%m-%d')
        return hist[['Date', 'Open', 'High', 'Low', 'Close', 'Volume']]
    except Exception:
        return None


# ===================================================================
# ESTADO DE LA APLICACIÓN (se carga una sola vez)
# ===================================================================

if 'gastos' not in st.session_state:
    st.session_state.gastos, st.session_state.ingresos = cargar_datos()

if 'presupuestos' not in st.session_state:
    st.session_state.presupuestos = {
        'Alquiler': 1000, 'Comida': 300, 'Transporte': 100,
        'Ocio': 200, 'Salud': 150, 'Educación': 100, 'Otros': 150
    }

gastos = st.session_state.gastos
ingresos = st.session_state.ingresos


# ===================================================================
# HEADER
# ===================================================================

col_logo, col_titulo = st.columns([1, 5])
with col_logo:
    st.markdown("# 💰")
with col_titulo:
    st.title("Dashboard Financiero Pro")
    st.caption("Gestiona tus finanzas personales y sigue el mercado en tiempo real")

st.markdown("---")


# ===================================================================
# SIDEBAR
# ===================================================================

with st.sidebar:
    # --- Filtros de fecha ---
    st.header("⚙️ Configuración")
    st.subheader("📅 Filtrar por Fecha")

    rango_predefinido = st.selectbox(
        "Selecciona período:",
        ["Todo", "Último mes", "Últimos 3 meses", "Este año", "Personalizado"]
    )

    fecha_fin = datetime.now()

    if rango_predefinido == "Último mes":
        fecha_inicio = fecha_fin - timedelta(days=30)
    elif rango_predefinido == "Últimos 3 meses":
        fecha_inicio = fecha_fin - timedelta(days=90)
    elif rango_predefinido == "Este año":
        fecha_inicio = datetime(fecha_fin.year, 1, 1)
    elif rango_predefinido == "Personalizado":
        col1, col2 = st.columns(2)
        with col1:
            fecha_inicio = st.date_input("Desde", value=fecha_fin - timedelta(days=30))
        with col2:
            fecha_fin = st.date_input("Hasta", value=fecha_fin)
        fecha_inicio = datetime.combine(fecha_inicio, datetime.min.time())
        fecha_fin = datetime.combine(fecha_fin, datetime.max.time())
    else:
        fecha_inicio = datetime(2000, 1, 1)

    gastos_filtrados = filtrar_por_fecha(gastos, fecha_inicio, fecha_fin)
    ingresos_filtrados = filtrar_por_fecha(ingresos, fecha_inicio, fecha_fin)

    st.markdown("---")

    # --- Acciones rápidas ---
    st.subheader("🚀 Acciones Rápidas")

    if st.button("📥 Exportar a Excel", use_container_width=True):
        try:
            exportar_a_excel(gastos_filtrados, ingresos_filtrados)
            st.success("✅ Archivo 'reporte_financiero.xlsx' creado")
        except Exception as e:
            st.error(f"Error al exportar: {e}")

    if st.button("🗑️ Limpiar todos los datos", use_container_width=True):
        if st.checkbox("⚠️ Confirmar borrado"):
            st.session_state.gastos = []
            st.session_state.ingresos = []
            guardar_datos([], [])
            st.success("Datos eliminados")
            st.rerun()

    st.markdown("---")

    # --- Nueva transacción ---
    st.header("➕ Nueva Transacción")

    tipo_transaccion = st.radio(
        "Tipo:", ["💵 Ingreso", "💸 Gasto"],
        label_visibility="collapsed"
    )

    if tipo_transaccion == "💵 Ingreso":
        with st.form("form_ingreso"):
            st.subheader("💵 Nuevo Ingreso")
            cantidad = st.number_input("Cantidad (€)", min_value=0.01, step=0.01, key="ing_cant")
            fuente = st.text_input("Fuente", placeholder="Ej: Salario, Freelance")
            fecha = st.date_input("Fecha", value=datetime.now())
            submitted = st.form_submit_button("✅ Añadir", use_container_width=True)

            if submitted and fuente:
                st.session_state.ingresos.append({
                    'cantidad': cantidad,
                    'fuente': fuente,
                    'fecha': fecha.strftime("%Y-%m-%d")
                })
                guardar_datos(st.session_state.gastos, st.session_state.ingresos)
                st.success(f"✅ {cantidad}€ añadidos")
                st.rerun()
    else:
        with st.form("form_gasto"):
            st.subheader("💸 Nuevo Gasto")
            cantidad = st.number_input("Cantidad (€)", min_value=0.01, step=0.01, key="gas_cant")
            categoria = st.selectbox("Categoría", list(st.session_state.presupuestos.keys()))
            descripcion = st.text_input("Descripción", placeholder="Ej: Compra supermercado")
            fecha = st.date_input("Fecha", value=datetime.now())
            submitted = st.form_submit_button("✅ Añadir", use_container_width=True)

            if submitted and descripcion:
                st.session_state.gastos.append({
                    'cantidad': cantidad,
                    'categoria': categoria,
                    'descripcion': descripcion,
                    'fecha': fecha.strftime("%Y-%m-%d")
                })
                guardar_datos(st.session_state.gastos, st.session_state.ingresos)
                st.success(f"✅ {cantidad}€ registrados")
                st.rerun()


# ===================================================================
# MÉTRICAS PERSONALES (barra superior)
# ===================================================================

total_ingresos = sum([i['cantidad'] for i in ingresos_filtrados])
total_gastos = sum([g['cantidad'] for g in gastos_filtrados])
balance = total_ingresos - total_gastos
porcentaje_ahorro = (balance / total_ingresos * 100) if total_ingresos > 0 else 0

col1, col2, col3, col4, col5 = st.columns(5)

with col1:
    st.metric(label="💵 Ingresos", value=f"{total_ingresos:,.0f}€")
with col2:
    st.metric(label="💸 Gastos", value=f"{total_gastos:,.0f}€")
with col3:
    st.metric(
        label="💰 Balance", value=f"{balance:,.0f}€",
        delta=f"{balance:,.0f}€",
        delta_color="normal" if balance >= 0 else "inverse"
    )
with col4:
    st.metric(label="📊 Ahorro", value=f"{porcentaje_ahorro:.1f}%")
with col5:
    gasto_promedio = total_gastos / len(gastos_filtrados) if gastos_filtrados else 0
    st.metric(label="📉 Gasto Medio", value=f"{gasto_promedio:,.0f}€")

st.markdown("---")


# ===================================================================
# TABS PRINCIPALES
# ===================================================================

tab1, tab2, tab3, tab4, tab5, tab6, tab7 = st.tabs([
    "📊 Dashboard",
    "🥧 Categorías",
    "📈 Tendencias",
    "🎯 Presupuestos",
    "📋 Transacciones",
    "📈 Bolsa & Cryptos",   # ← NUEVO
    "💱 Tipos de Cambio"    # ← NUEVO
])


# ===================================================================
# TAB 1: DASHBOARD PERSONAL
# ===================================================================

with tab1:
    st.header("📊 Vista General")
    col1, col2 = st.columns(2)

    with col1:
        fig = go.Figure(data=[
            go.Bar(name='Ingresos', x=['Ingresos'], y=[total_ingresos], marker_color='#4CAF50'),
            go.Bar(name='Gastos', x=['Gastos'], y=[total_gastos], marker_color='#F44336'),
            go.Bar(name='Balance', x=['Balance'], y=[balance],
                   marker_color='#2196F3' if balance >= 0 else '#FF9800')
        ])
        fig.update_layout(title='Resumen Financiero', yaxis_title='Cantidad (€)', showlegend=False, height=400)
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.subheader("🎯 Objetivo de Ahorro")
        objetivo_ahorro = 20
        progreso = max(0.0, min(porcentaje_ahorro / objetivo_ahorro, 1.0))
        st.progress(progreso)
        st.write(f"**{porcentaje_ahorro:.1f}%** de {objetivo_ahorro}% objetivo")

        if porcentaje_ahorro >= objetivo_ahorro:
            st.success("🎉 ¡Objetivo cumplido!")
        elif porcentaje_ahorro >= objetivo_ahorro * 0.5:
            st.info("💪 ¡Buen progreso!")
        else:
            st.warning("⚠️ Necesitas ahorrar más")

        st.markdown("---")
        st.subheader("📊 Distribución")
        porcentaje_gastos = (total_gastos / total_ingresos * 100) if total_ingresos > 0 else 0
        col_a, col_b = st.columns(2)
        with col_a:
            st.metric("Gastos", f"{porcentaje_gastos:.1f}%")
        with col_b:
            st.metric("Ahorro", f"{porcentaje_ahorro:.1f}%")


# ===================================================================
# TAB 2: CATEGORÍAS
# ===================================================================

with tab2:
    st.header("🥧 Análisis por Categorías")

    if gastos_filtrados:
        categorias_gastos = {}
        for gasto in gastos_filtrados:
            cat = gasto['categoria']
            categorias_gastos[cat] = categorias_gastos.get(cat, 0) + gasto['cantidad']

        col1, col2 = st.columns([2, 1])

        with col1:
            fig = px.pie(
                values=list(categorias_gastos.values()),
                names=list(categorias_gastos.keys()),
                title='Distribución de Gastos por Categoría',
                hole=0.4,
                color_discrete_sequence=px.colors.qualitative.Set3
            )
            fig.update_traces(textposition='inside', textinfo='percent+label')
            fig.update_layout(height=500)
            st.plotly_chart(fig, use_container_width=True)

        with col2:
            st.subheader("💰 Ranking")
            df_ranking = pd.DataFrame(
                list(categorias_gastos.items()), columns=['Categoría', 'Total']
            ).sort_values('Total', ascending=False)

            for idx, row in df_ranking.iterrows():
                porcentaje = (row['Total'] / total_gastos * 100)
                st.metric(label=row['Categoría'], value=f"{row['Total']:,.0f}€", delta=f"{porcentaje:.1f}%")
    else:
        st.info("📝 No hay gastos en el período seleccionado")


# ===================================================================
# TAB 3: TENDENCIAS
# ===================================================================

with tab3:
    st.header("📈 Análisis de Tendencias")

    if gastos_filtrados or ingresos_filtrados:
        df_gastos = pd.DataFrame(gastos_filtrados) if gastos_filtrados else pd.DataFrame()
        df_ingresos = pd.DataFrame(ingresos_filtrados) if ingresos_filtrados else pd.DataFrame()

        fig = go.Figure()

        if not df_gastos.empty:
            gastos_por_fecha = df_gastos.groupby('fecha')['cantidad'].sum().reset_index()
            fig.add_trace(go.Scatter(
                x=gastos_por_fecha['fecha'], y=gastos_por_fecha['cantidad'],
                mode='lines+markers', name='Gastos',
                line=dict(color='#F44336', width=3), marker=dict(size=10)
            ))

        if not df_ingresos.empty:
            ingresos_por_fecha = df_ingresos.groupby('fecha')['cantidad'].sum().reset_index()
            fig.add_trace(go.Scatter(
                x=ingresos_por_fecha['fecha'], y=ingresos_por_fecha['cantidad'],
                mode='lines+markers', name='Ingresos',
                line=dict(color='#4CAF50', width=3), marker=dict(size=10)
            ))

        fig.update_layout(
            title='Evolución Temporal', xaxis_title='Fecha',
            yaxis_title='Cantidad (€)', hovermode='x unified', height=500
        )
        st.plotly_chart(fig, use_container_width=True)

        col1, col2, col3 = st.columns(3)
        if gastos_filtrados:
            with col1:
                st.metric("💸 Gasto máximo", f"{max(g['cantidad'] for g in gastos_filtrados):,.0f}€")
            with col2:
                st.metric("💸 Gasto mínimo", f"{min(g['cantidad'] for g in gastos_filtrados):,.0f}€")
            with col3:
                medio = sum(g['cantidad'] for g in gastos_filtrados) / len(gastos_filtrados)
                st.metric("💸 Gasto medio", f"{medio:,.0f}€")
    else:
        st.info("📝 No hay datos suficientes para mostrar tendencias")


# ===================================================================
# TAB 4: PRESUPUESTOS
# ===================================================================

with tab4:
    st.header("🎯 Control de Presupuestos")
    st.info("💡 Establece presupuestos mensuales por categoría y controla tus gastos")

    with st.expander("✏️ Editar Presupuestos"):
        for categoria in st.session_state.presupuestos.keys():
            nuevo_presupuesto = st.number_input(
                f"{categoria}", min_value=0.0,
                value=float(st.session_state.presupuestos[categoria]),
                step=10.0, key=f"pres_{categoria}"
            )
            st.session_state.presupuestos[categoria] = nuevo_presupuesto

    if gastos_filtrados:
        st.subheader("📊 Presupuesto vs Real")
        categorias_gastos = {}
        for gasto in gastos_filtrados:
            cat = gasto['categoria']
            categorias_gastos[cat] = categorias_gastos.get(cat, 0) + gasto['cantidad']

        for categoria, presupuesto in st.session_state.presupuestos.items():
            gasto_real = categorias_gastos.get(categoria, 0)
            porcentaje_usado = (gasto_real / presupuesto * 100) if presupuesto > 0 else 0
            diferencia = presupuesto - gasto_real

            col1, col2, col3 = st.columns([2, 1, 1])
            with col1:
                st.write(f"**{categoria}**")
                if porcentaje_usado > 100:
                    st.progress(1.0)
                    st.error(f"⚠️ Excedido en {abs(diferencia):,.0f}€")
                elif porcentaje_usado > 80:
                    st.progress(max(0.0, min(porcentaje_usado / 100, 1.0)))
                    st.warning(f"⚡ Quedan {diferencia:,.0f}€")
                else:
                    st.progress(max(0.0, min(porcentaje_usado / 100, 1.0)))
                    st.success(f"✅ Quedan {diferencia:,.0f}€")
            with col2:
                st.metric("Presupuesto", f"{presupuesto:,.0f}€")
            with col3:
                st.metric("Gastado", f"{gasto_real:,.0f}€",
                         delta=f"{porcentaje_usado:.0f}%", delta_color="inverse")
            st.markdown("---")
    else:
        st.info("📝 No hay gastos para comparar con presupuestos")


# ===================================================================
# TAB 5: TRANSACCIONES
# ===================================================================

with tab5:
    st.header("📋 Detalle de Transacciones")
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("💸 Gastos")
        if gastos_filtrados:
            df = pd.DataFrame(gastos_filtrados).sort_values('fecha', ascending=False)
            st.dataframe(df[['fecha', 'categoria', 'descripcion', 'cantidad']],
                        hide_index=True, use_container_width=True, height=400)
            st.caption(f"Total: {len(gastos_filtrados)} transacciones | {total_gastos:,.2f}€")
        else:
            st.info("No hay gastos en el período seleccionado")

    with col2:
        st.subheader("💵 Ingresos")
        if ingresos_filtrados:
            df = pd.DataFrame(ingresos_filtrados).sort_values('fecha', ascending=False)
            st.dataframe(df[['fecha', 'fuente', 'cantidad']],
                        hide_index=True, use_container_width=True, height=400)
            st.caption(f"Total: {len(ingresos_filtrados)} transacciones | {total_ingresos:,.2f}€")
        else:
            st.info("No hay ingresos en el período seleccionado")


# ===================================================================
# TAB 6: BOLSA & CRIPTOMONEDAS ← NUEVO MÓDULO
# ===================================================================

with tab6:
    st.header("📈 Bolsa & Criptomonedas")
    st.caption("Datos en tiempo real de Yahoo Finance · Se actualiza cada 5 minutos")

    # Selector: acciones o criptos
    tipo_activo = st.radio(
        "Selecciona tipo de activo:",
        ["📈 Acciones", "₿ Criptomonedas"],
        horizontal=True
    )

    activos = ACCIONES if tipo_activo == "📈 Acciones" else CRYPTOS
    moneda = "$" if tipo_activo == "📈 Acciones" else "$"

    # --- TABLA DE PRECIOS EN TIEMPO REAL ---
    st.subheader(f"💹 Precios Actuales")

    # Crear un spinner mientras carga
    with st.spinner("📡 Cargando datos del mercado..."):
        datos_activos = []
        for simbolo, nombre in activos.items():
            dato = obtener_precio(simbolo)
            if dato:
                datos_activos.append(dato)

    if datos_activos:
        # Mostrar métricas de los primeros 4 activos
        cols = st.columns(4)
        for i, dato in enumerate(datos_activos[:4]):
            with cols[i]:
                color_delta = "normal" if dato['cambio_pct'] >= 0 else "inverse"
                st.metric(
                    label=dato['nombre'],
                    value=f"{moneda}{dato['precio']:,.2f}",
                    delta=f"{dato['cambio_pct']:+.2f}%",
                    delta_color=color_delta
                )

        st.markdown("---")

        # Tabla completa
        df_activos = pd.DataFrame(datos_activos)
        df_activos['Indicador'] = df_activos['cambio_pct'].apply(
            lambda x: "🟢 ▲" if x >= 0 else "🔴 ▼"
        )
        df_activos['Precio'] = df_activos['precio'].apply(lambda x: f"{moneda}{x:,.2f}")
        df_activos['Cambio %'] = df_activos['cambio_pct'].apply(lambda x: f"{x:+.2f}%")
        df_activos['Apertura'] = df_activos['apertura'].apply(lambda x: f"{moneda}{x:,.2f}")
        df_activos['Máximo'] = df_activos['maximo'].apply(lambda x: f"{moneda}{x:,.2f}")
        df_activos['Mínimo'] = df_activos['minimo'].apply(lambda x: f"{moneda}{x:,.2f}")

        st.dataframe(
            df_activos[['nombre', 'Indicador', 'Precio', 'Cambio %', 'Apertura', 'Máximo', 'Mínimo']],
            hide_index=True, use_container_width=True
        )

        # --- GRÁFICO HISTÓRICO ---
        st.markdown("---")
        st.subheader("📊 Gráfico Histórico")

        # Selectores para el gráfico
        col1, col2 = st.columns(2)
        with col1:
            simbolo_seleccionado = st.selectbox(
                "Selecciona activo:",
                list(activos.keys()),
                format_func=lambda x: activos[x]
            )
        with col2:
            periodo_seleccionado = st.selectbox(
                "Período:",
                ['1mo', '3mo', '6mo', '1y', '2y'],
                format_func=lambda x: {
                    '1mo': '1 Mes', '3mo': '3 Meses', '6mo': '6 Meses',
                    '1y': '1 Año', '2y': '2 Años'
                }[x]
            )

        with st.spinner("📡 Cargando historial..."):
            historico = obtener_historico(simbolo_seleccionado, periodo_seleccionado)

        if historico is not None:
            fig = go.Figure()

            # Gráfico de vela (candlestick) profesional
            fig.add_trace(go.Candlestick(
                x=historico['Date'],
                open=historico['Open'],
                high=historico['High'],
                low=historico['Low'],
                close=historico['Close'],
                name='Precio'
            ))

            # Media móvil 20 días
            historico['MA20'] = historico['Close'].rolling(window=20).mean()
            fig.add_trace(go.Scatter(
                x=historico['Date'],
                y=historico['MA20'],
                mode='lines',
                name='Media Móvil 20d',
                line=dict(color='#FF9800', width=2)
            ))

            nombre_activo = activos[simbolo_seleccionado]
            fig.update_layout(
                title=f'{nombre_activo} - Evolución de Precio',
                yaxis_title='Precio ($)',
                xaxis_title='Fecha',
                height=550,
                xaxis_rangeslider_visible=False,
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
            )

            st.plotly_chart(fig, use_container_width=True)

            # Estadísticas del período
            col1, col2, col3, col4 = st.columns(4)
            precio_inicio = float(historico['Close'].iloc[0])
            precio_fin = float(historico['Close'].iloc[-1])
            cambio_total = ((precio_fin - precio_inicio) / precio_inicio) * 100
            maximo_periodo = float(historico['High'].max())
            minimo_periodo = float(historico['Low'].min())

            with col1:
                st.metric("Precio Inicio", f"${precio_inicio:,.2f}")
            with col2:
                st.metric("Precio Final", f"${precio_fin:,.2f}",
                         delta=f"{cambio_total:+.2f}%",
                         delta_color="normal" if cambio_total >= 0 else "inverse")
            with col3:
                st.metric("Máximo Período", f"${maximo_periodo:,.2f}")
            with col4:
                st.metric("Mínimo Período", f"${minimo_periodo:,.2f}")
        else:
            st.warning("No se pudo cargar el historial. Inténtalo de nuevo.")
    else:
        st.warning("⚠️ No se pudieron cargar los datos del mercado. Comprueba tu conexión a internet.")


# ===================================================================
# TAB 7: TIPOS DE CAMBIO ← NUEVO MÓDULO
# ===================================================================

with tab7:
    st.header("💱 Tipos de Cambio")
    st.caption("Datos en tiempo real · Se actualiza cada 5 minutos")

    with st.spinner("📡 Cargando tipos de cambio..."):
        datos_divisas = []
        for simbolo, nombre in DIVISAS.items():
            dato = obtener_precio(simbolo)
            if dato:
                dato['nombre'] = nombre
                datos_divisas.append(dato)

    if datos_divisas:
        # Métricas principales
        cols = st.columns(len(datos_divisas))
        for i, dato in enumerate(datos_divisas):
            with cols[i]:
                st.metric(
                    label=dato['nombre'],
                    value=f"{dato['precio']:.4f}",
                    delta=f"{dato['cambio_pct']:+.4f}%",
                    delta_color="normal" if dato['cambio_pct'] >= 0 else "inverse"
                )

        st.markdown("---")

        # Calculadora de conversión
        st.subheader("🧮 Calculadora de Conversión")

        col1, col2, col3 = st.columns(3)

        with col1:
            cantidad_convertir = st.number_input("Cantidad a convertir", min_value=0.0, value=1000.0, step=100.0)

        with col2:
            origen = st.selectbox("Moneda origen", ["EUR", "USD", "GBP"])

        with col3:
            destino = st.selectbox("Moneda destino", ["USD", "EUR", "GBP", "JPY"])

        # Buscar el tipo de cambio correspondiente
        pares_disponibles = {
            ('EUR', 'USD'): 'EURUSD=X',
            ('USD', 'EUR'): 'USDEUR=X',
            ('GBP', 'USD'): 'GBPUSD=X',
            ('USD', 'GBP'): 'USDGBP=X',
            ('USD', 'JPY'): 'USDJPY=X',
        }

        par_clave = (origen, destino)

        if origen == destino:
            st.info(f"💡 {cantidad_convertir:,.2f} {origen} = {cantidad_convertir:,.2f} {destino}")
        elif par_clave in pares_disponibles:
            simbolo_par = pares_disponibles[par_clave]
            dato_par = obtener_precio(simbolo_par)
            if dato_par:
                resultado = cantidad_convertir * dato_par['precio']
                st.success(f"💱 **{cantidad_convertir:,.2f} {origen} = {resultado:,.2f} {destino}**")
                st.caption(f"Tipo de cambio: 1 {origen} = {dato_par['precio']:.4f} {destino}")
            else:
                st.warning("No se pudo obtener el tipo de cambio")
        else:
            st.warning(f"Par {origen}/{destino} no disponible. Prueba otra combinación.")

        st.markdown("---")

        # Tabla resumen
        st.subheader("📊 Resumen de Tipos de Cambio")
        df_divisas = pd.DataFrame(datos_divisas)
        df_divisas['Tipo'] = df_divisas['precio'].apply(lambda x: f"{x:.4f}")
        df_divisas['Cambio %'] = df_divisas['cambio_pct'].apply(lambda x: f"{x:+.4f}%")
        df_divisas['Indicador'] = df_divisas['cambio_pct'].apply(
            lambda x: "🟢 ▲" if x >= 0 else "🔴 ▼"
        )

        st.dataframe(
            df_divisas[['nombre', 'Indicador', 'Tipo', 'Cambio %']],
            hide_index=True, use_container_width=True
        )
    else:
        st.warning("⚠️ No se pudieron cargar los tipos de cambio. Comprueba tu conexión.")


# ===================================================================
# FOOTER
# ===================================================================

st.markdown("---")
col1, col2, col3 = st.columns([2, 1, 1])
with col1:
    st.caption(f"💡 Dashboard Financiero Pro | {datetime.now().strftime('%d/%m/%Y %H:%M')}")
with col2:
    st.caption(f"📊 {len(gastos)} gastos totales")
with col3:
    st.caption(f"💵 {len(ingresos)} ingresos totales")

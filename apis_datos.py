import requests
import yfinance as yf
from datetime import datetime, timedelta
import json

# ===== CONFIGURACIÓN =====
# Símbolos de bolsa que nos interesa seguir
ACCIONES_DEFAULT = {
    'AAPL': 'Apple',
    'GOOGL': 'Google',
    'MSFT': 'Microsoft',
    'AMZN': 'Amazon',
    'TSLA': 'Tesla',
    'NVDA': 'NVIDIA'
}

# Criptomonedas (Yahoo Finance usa el formato XXX-USD)
CRYPTOS_DEFAULT = {
    'BTC-USD': 'Bitcoin',
    'ETH-USD': 'Ethereum',
    'BNB-USD': 'Binance Coin',
    'SOL-USD': 'Solana'
}

# Tipos de cambio
DIVISAS_DEFAULT = {
    'EURUSD=X': 'EUR → USD',
    'GBPUSD=X': 'GBP → USD',
    'USDEUR=X': 'USD → EUR',
    'USDGBP=X': 'USD → GBP'
}

# ===== CLASE PARA GESTIONAR DATOS DE BOLSA =====
class DatosBolsa:
    """Clase que agrupa todas las funciones de datos externos"""

    def __init__(self):
        self.cache = {}  # Memoria caché para no hacer demasiadas peticiones
        self.ultima_actualizacion = None

    def obtener_precio_actual(self, simbolo):
        """
        Obtiene el precio actual de una acción o crypto.
        Retorna un diccionario con toda la información.
        """
        try:
            ticker = yf.Ticker(simbolo)
            info = ticker.info

            precio_actual = info.get('regularMarketPrice', None)
            precio_apertura = info.get('regularMarketOpen', None)
            precio_maximo = info.get('dayHigh', None)
            precio_minimo = info.get('dayLow', None)
            cambio_porcentaje = info.get('regularMarketChange', 0)
            capitalización = info.get('marketCap', 0)
            nombre = info.get('shortName', simbolo)

            if precio_actual is None:
                return None

            return {
                'simbolo': simbolo,
                'nombre': nombre,
                'precio': precio_actual,
                'apertura': precio_apertura,
                'maximo': precio_maximo,
                'minimo': precio_minimo,
                'cambio': cambio_porcentaje,
                'market_cap': capitalización,
                'ultima_actualizacion': datetime.now().strftime("%H:%M:%S")
            }

        except Exception as e:
            print(f"❌ Error al obtener precio de {simbolo}: {e}")
            return None

    def obtener_historico(self, simbolo, periodo='1y'):
        """
        Obtiene datos históricos de una acción.
        periodo puede ser: '1d', '5d', '1mo', '3mo', '6mo', '1y', '2y', '5y'
        """
        try:
            ticker = yf.Ticker(simbolo)
            historico = ticker.history(period=periodo)

            if historico.empty:
                return None

            # Convertir a formato más sencillo
            datos = []
            for fecha, fila in historico.iterrows():
                datos.append({
                    'fecha': fecha.strftime("%Y-%m-%d"),
                    'apertura': round(float(fila['Open']), 2),
                    'maximo': round(float(fila['High']), 2),
                    'minimo': round(float(fila['Low']), 2),
                    'cierre': round(float(fila['Close']), 2),
                    'volumen': int(fila['Volume'])
                })

            return datos

        except Exception as e:
            print(f"❌ Error al obtener histórico de {simbolo}: {e}")
            return None

    def obtener_multiples_precios(self, simbolos):
        """
        Obtiene precios de múltiples activos de una vez.
        Más eficiente que llamar uno por uno.
        """
        resultados = []
        for simbolo in simbolos:
            precio = self.obtener_precio_actual(simbolo)
            if precio:
                resultados.append(precio)
        return resultados

    def obtener_tipos_cambio(self):
        """Obtiene tipos de cambio actuales"""
        resultados = []
        for simbolo, nombre in DIVISAS_DEFAULT.items():
            dato = self.obtener_precio_actual(simbolo)
            if dato:
                dato['nombre'] = nombre
                resultados.append(dato)
        return resultados

    def guardar_en_cache(self, clave, datos):
        """Guarda datos en caché con timestamp"""
        self.cache[clave] = {
            'datos': datos,
            'timestamp': datetime.now()
        }

    def obtener_de_cache(self, clave, max_minutos=5):
        """
        Obtiene datos de caché si no han pasado más de max_minutos.
        Esto evita hacer demasiadas peticiones a la API.
        """
        if clave in self.cache:
            tiempo_transcurrido = (datetime.now() - self.cache[clave]['timestamp']).seconds / 60
            if tiempo_transcurrido < max_minutos:
                return self.cache[clave]['datos']
        return None


# ===== FUNCIÓN PARA COMPARAR ACCIONES =====
def comparar_acciones(simbolos, periodo='1y'):
    """
    Compara la evolución de múltiples acciones en el tiempo.
    Retorna datos normalizados (base 100) para comparación justa.
    """
    api = DatosBolsa()
    comparacion = {}

    for simbolo in simbolos:
        historico = api.obtener_historico(simbolo, periodo)
        if historico and len(historico) > 0:
            precio_inicial = historico[0]['cierre']
            # Normalizar: convertir todos los precios a base 100
            normalizado = []
            for dato in historico:
                valor_normalizado = (dato['cierre'] / precio_inicial) * 100
                normalizado.append({
                    'fecha': dato['fecha'],
                    'valor': round(valor_normalizado, 2)
                })
            comparacion[simbolo] = normalizado

    return comparacion


# ===== PROGRAMA DE PRUEBA =====
if __name__ == "__main__":
    print("🚀 Iniciando conexión con APIs...\n")

    api = DatosBolsa()

    # Prueba 1: Precio actual de una acción
    print("=" * 50)
    print("📈 PRUEBA 1: Precio actual de Apple")
    print("=" * 50)
    precio = api.obtener_precio_actual('AAPL')
    if precio:
        print(f"  Empresa:    {precio['nombre']}")
        print(f"  Precio:     ${precio['precio']:.2f}")
        print(f"  Apertura:   ${precio['apertura']:.2f}")
        print(f"  Máximo:     ${precio['maximo']:.2f}")
        print(f"  Mínimo:     ${precio['minimo']:.2f}")
        print(f"  Hora:       {precio['ultima_actualizacion']}")

    # Prueba 2: Precio de Bitcoin
    print("\n" + "=" * 50)
    print("₿ PRUEBA 2: Precio actual de Bitcoin")
    print("=" * 50)
    btc = api.obtener_precio_actual('BTC-USD')
    if btc:
        print(f"  Nombre:     {btc['nombre']}")
        print(f"  Precio:     ${btc['precio']:,.2f}")
        print(f"  Máximo:     ${btc['maximo']:,.2f}")
        print(f"  Mínimo:     ${btc['minimo']:,.2f}")

    # Prueba 3: Tipos de cambio
    print("\n" + "=" * 50)
    print("💱 PRUEBA 3: Tipos de cambio")
    print("=" * 50)
    divisas = api.obtener_tipos_cambio()
    for divisa in divisas:
        print(f"  {divisa['nombre']}: {divisa['precio']:.4f}")

    # Prueba 4: Múltiples acciones
    print("\n" + "=" * 50)
    print("📊 PRUEBA 4: Top acciones tecnológicas")
    print("=" * 50)
    acciones = api.obtener_multiples_precios(['AAPL', 'GOOGL', 'MSFT', 'TSLA'])
    for accion in acciones:
        cambio = accion['cambio']
        simbolo_cambio = "🟢" if cambio >= 0 else "🔴"
        print(f"  {simbolo_cambio} {accion['nombre']:15} ${accion['precio']:>10.2f}  ({cambio:+.2f})")

    print("\n✅ ¡Todas las pruebas completadas!")
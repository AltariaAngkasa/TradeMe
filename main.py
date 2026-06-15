import MetaTrader5 as mt5
import pandas as pd
import pandas_ta as ta
import time
import requests
from datetime import datetime

# --- KONFIGURASI ---
TOKEN_BOT = "8724683850:AAHtTSuZyMwnmuEHwQLIEnOapnvqK3qmU2U" # Catatan: Hati-hati membagikan token secara publik
CHAT_ID = "1359763047"

# 1. UBAH KE LIST: Masukkan pair apa saja yang ingin discan di sini
SYMBOLS = ["XAUUSD", "EURUSD", "GBPUSD", "USDJPY", "USDCAD"] 

TIMEFRAME = mt5.TIMEFRAME_H1
EMA_FAST = 50   # Diubah menjadi 50 sesuai logika tren
EMA_SLOW = 200  # Diubah menjadi 200 sesuai logika tren

# 2. UBAH KE DICTIONARY: Menyimpan waktu sinyal terakhir untuk tiap-tiap pair
waktu_sinyal_terakhir = {simbol: None for simbol in SYMBOLS}

# --- FUNGSI TELEGRAM ---
def kirim_telegram(pesan):
    url = f"https://api.telegram.org/bot{TOKEN_BOT}/sendMessage"
    payload = {"chat_id": CHAT_ID, "text": pesan, "parse_mode": "Markdown"}
    try:
        requests.post(url, json=payload)
    except Exception as e:
        print(f"Gagal kirim Telegram: {e}")

# --- FUNGSI AMBIL DATA MT5 ---
def ambil_data(simbol, tf, jumlah_bar):
    rates = mt5.copy_rates_from_pos(simbol, tf, 0, jumlah_bar)
    if rates is None:
        return pd.DataFrame()
    df = pd.DataFrame(rates)
    df['time'] = pd.to_datetime(df['time'], unit='s')
    return df

# --- LOGIKA TRADING ---
def cek_sinyal(simbol): # 3. Tambahkan parameter 'simbol'
    global waktu_sinyal_terakhir
    
    # print(f"[{datetime.now().strftime('%H:%M:%S')}] Memantau {simbol}...") # Opsional: Dinyalakan jika ingin melihat log detail
    
    # Ambil data 300 candle terakhir untuk pair saat ini
    df = ambil_data(simbol, TIMEFRAME, 300)
    if df.empty:
        print(f"Gagal mengambil data dari MT5 untuk {simbol}")
        return

    # Hitung Indikator EMA
    df['EMA_FAST'] = ta.ema(df['close'], length=EMA_FAST)
    df['EMA_SLOW'] = ta.ema(df['close'], length=EMA_SLOW)

    # Ambil nilai candle yang baru saja closed (curr) dan sebelumnya (prev)
    curr = df.iloc[-2]  
    prev = df.iloc[-3]  
    waktu_candle_sekarang = curr['time']

    # 4. CEK DICTIONARY: Jika candle ini sudah pernah dikirim sinyalnya untuk pair ini, lewati
    if waktu_candle_sekarang == waktu_sinyal_terakhir[simbol]:
        return

    # Identifikasi Pola Engulfing
    # --- Deteksi Bullish Engulfing ---
    prev_bearish = prev['close'] < prev['open']
    curr_bullish = curr['close'] > curr['open']
    menelan_ke_atas = (curr['close'] > prev['open']) and (curr['open'] <= prev['close'])
    is_bullish_engulfing = prev_bearish and curr_bullish and menelan_ke_atas

    # --- Deteksi Bearish Engulfing ---
    prev_bullish = prev['close'] > prev['open']
    curr_bearish = curr['close'] < curr['open']
    menelan_ke_bawah = (curr['close'] < prev['open']) and (curr['open'] >= prev['close'])
    is_bearish_engulfing = prev_bullish and curr_bearish and menelan_ke_bawah

    # Logika Filter Tren & Pengiriman Sinyal
    # KONDISI 1: UPTREND (EMA FAST > EMA SLOW)
    if curr['EMA_FAST'] > curr['EMA_SLOW']:
        if is_bullish_engulfing:
            pesan = f"🟢 **Sinyal Bull Engulfing (H1)**\nPair: {simbol}\nHati hati dan siap siap~"
            kirim_telegram(pesan)
            print(f"[{datetime.now().strftime('%H:%M:%S')}] Sinyal Bullish Engulfing {simbol} terkirim!")
            waktu_sinyal_terakhir[simbol] = waktu_candle_sekarang # Catat waktu untuk pair ini

    # KONDISI 2: DOWNTREND (EMA FAST < EMA SLOW)
    elif curr['EMA_FAST'] < curr['EMA_SLOW']:
        if is_bearish_engulfing:
            pesan = f"🔴 **Sinyal Bear Engulfing (H1)**\nPair: {simbol}\nHati hati dan siap siap~"
            kirim_telegram(pesan)
            print(f"[{datetime.now().strftime('%H:%M:%S')}] Sinyal Bearish Engulfing {simbol} terkirim!")
            waktu_sinyal_terakhir[simbol] = waktu_candle_sekarang # Catat waktu untuk pair ini

# --- EKSEKUSI UTAMA ---
if not mt5.initialize():
    print("Gagal inisialisasi MT5. Pastikan MetaTrader 5 sedang terbuka.")
    quit()

print("Bot Asisten Engulfing Multi-Pair Aktif...")
print(f"Memantau pair: {', '.join(SYMBOLS)}")
kirim_telegram("🤖 **Alright, Let's do this! Monitoring Multi-Pair Started!**")

try:
    while True:
        # 5. LOOPING PAIR: Lakukan pengecekan untuk setiap pair secara bergantian
        for simbol in SYMBOLS:
            cek_sinyal(simbol)
            
        # Tunggu 60 detik sebelum scan semua pair lagi
        time.sleep(60)
except KeyboardInterrupt:
    print("\nBot dimatikan oleh pengguna.")
    mt5.shutdown()

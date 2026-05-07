# generate_medium_data.py
# ГЕНЕРАТОР СРЕДНИХ ДАННЫХ (миллионы записей)

import pyodbc
import random
from datetime import datetime, timedelta
from faker import Faker
import time

CONNECTION_STRING = (
    "DRIVER={ODBC Driver 17 for SQL Server};"
    r"SERVER=localhost\SQLEXPRESS;"
    "DATABASE=MobileOperator;"
    "Trusted_Connection=yes;"
)

fake = Faker('ru_RU')
PHONE_CODES = ['903', '905', '906', '909', '910', '915', '916', '917', '919', 
               '920', '921', '922', '923', '924', '925', '926', '927', '928', '929']

# =====================================================
# КОНФИГУРАЦИЯ - НУЖНЫЕ ОБЪЁМЫ
# =====================================================
SUBSCRIBER_COUNT = 1_000_000          # 1M абонентов
CALLS_PER_SUBSCRIBER = 10             # 10M звонков (1M * 10)
MESSAGES_PER_SUBSCRIBER = 5           # 5M сообщений (1M * 5)
INTERNET_PER_SUBSCRIBER = 20          # 20M интернет-сессий (1M * 20)
PAYMENTS_PER_SUBSCRIBER = 2           # 2M платежей (1M * 2)

YEARS_OF_HISTORY = 5                  # 5 лет истории

BATCH_SIZE = 10000
COMMIT_INTERVAL = 50000

def random_date(start, end):
    if start >= end:
        return start
    days = (end - start).days
    return start + timedelta(days=random.randint(0, days))

def random_phone():
    code = random.choice(PHONE_CODES)
    return f"7{code}{random.randint(1000000, 9999999)}"

def format_time(seconds):
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    secs = seconds % 60
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"

print("=" * 70)
print("ГЕНЕРАТОР ДАННЫХ ДЛЯ МОБИЛЬНОГО ОПЕРАТОРА")
print("=" * 70)
print(f"\nЦЕЛЕВЫЕ ОБЪЁМЫ:")
print(f"  📱 Абонентов: {SUBSCRIBER_COUNT:,}")
print(f"  📞 Звонков: {SUBSCRIBER_COUNT * CALLS_PER_SUBSCRIBER:,}")
print(f"  💬 Сообщений: {SUBSCRIBER_COUNT * MESSAGES_PER_SUBSCRIBER:,}")
print(f"  🌐 Интернет-сессий: {SUBSCRIBER_COUNT * INTERNET_PER_SUBSCRIBER:,}")
print(f"  💰 Платежей: {SUBSCRIBER_COUNT * PAYMENTS_PER_SUBSCRIBER:,}")
print(f"\nНажмите Enter для начала...")
input()

start_total = time.time()

conn = pyodbc.connect(CONNECTION_STRING)
cursor = conn.cursor()

# =====================================================
# 1. ОЧИСТКА ТАБЛИЦ
# =====================================================
print("\n1. ОЧИСТКА ТАБЛИЦ...")
cursor.execute("DELETE FROM Calls")
cursor.execute("DELETE FROM Messages")
cursor.execute("DELETE FROM InternetSessions")
cursor.execute("DELETE FROM Payments")
cursor.execute("DELETE FROM BalanceHistory")
cursor.execute("DELETE FROM Subscribers")
conn.commit()
print("   ✅ Таблицы очищены")

# =====================================================
# 2. ГЕНЕРАЦИЯ АБОНЕНТОВ (1M)
# =====================================================
print("\n" + "=" * 70)
print(f"2. ГЕНЕРАЦИЯ АБОНЕНТОВ ({SUBSCRIBER_COUNT:,} шт.)")
print("=" * 70)

end_date = datetime(2025, 3, 31)
start_date = end_date - timedelta(days=YEARS_OF_HISTORY * 365)

start_time = time.time()

for i in range(SUBSCRIBER_COUNT):
    if i % 50000 == 0 and i > 0:
        elapsed = time.time() - start_time
        rate = i / elapsed
        print(f"   Прогресс: {i:,}/{SUBSCRIBER_COUNT:,} ({i/SUBSCRIBER_COUNT*100:.1f}%) - {rate:.0f} зап/сек")
    
    code = PHONE_CODES[i % len(PHONE_CODES)]
    phone = f"7{code}{i:07d}"
    activation = random_date(start_date, end_date)
    
    if activation.year < 2010:
        tariff = random.choice([3, 5])
    elif activation.year < 2015:
        tariff = random.choice([2, 3, 5])
    elif activation.year < 2020:
        tariff = random.choice([1, 2, 3, 5])
    else:
        tariff = random.randint(1, 6)
    
    cursor.execute("""
        INSERT INTO Subscribers (
            PhoneNumber, IMSI, FirstName, LastName, MiddleName,
            BirthDate, RegistrationAddress, TariffID, ActivationDate,
            CurrentBalance
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        phone,
        f"250{i:011d}",
        fake.first_name(),
        fake.last_name(),
        fake.middle_name() if random.random() > 0.3 else None,
        fake.date_of_birth(minimum_age=18, maximum_age=80),
        fake.city(),
        tariff,
        activation,
        round(random.uniform(-100, 1000), 2)
    ))
    
    if (i + 1) % 10000 == 0:
        conn.commit()

conn.commit()

elapsed = time.time() - start_time
print(f"\n   ✅ Создано абонентов: {SUBSCRIBER_COUNT:,} за {elapsed/60:.2f} минут")

# Получаем ID всех абонентов
print("   Загрузка ID абонентов...")
cursor.execute("SELECT SubscriberID, ActivationDate FROM Subscribers")
subscribers = cursor.fetchall()
print(f"   Загружено {len(subscribers):,} ID")

# =====================================================
# 3. ГЕНЕРАЦИЯ ЗВОНКОВ (10M)
# =====================================================
print("\n" + "=" * 70)
print(f"3. ГЕНЕРАЦИЯ ЗВОНКОВ ({SUBSCRIBER_COUNT * CALLS_PER_SUBSCRIBER:,} шт.)")
print("=" * 70)

total_calls = 0
batch = []
start_time = time.time()

for idx, (sub_id, act_date) in enumerate(subscribers):
    if idx % 50000 == 0 and idx > 0:
        elapsed = time.time() - start_time
        rate = total_calls / elapsed if elapsed > 0 else 0
        eta = (SUBSCRIBER_COUNT * CALLS_PER_SUBSCRIBER - total_calls) / rate if rate > 0 else 0
        print(f"   Прогресс: {idx:,}/{len(subscribers):,} абонентов | Звонков: {total_calls:,} ({total_calls/(SUBSCRIBER_COUNT*CALLS_PER_SUBSCRIBER)*100:.1f}%)")
    
    sub_start = max(act_date, end_date - timedelta(days=YEARS_OF_HISTORY * 365))
    
    for _ in range(CALLS_PER_SUBSCRIBER):
        call_time = random_date(sub_start, end_date)
        duration = random.randint(10, 600)
        
        batch.append((
            sub_id,
            call_time,
            call_time + timedelta(seconds=duration),
            random_phone(),
            random.choice(['Incoming', 'Outgoing']),
            0,
            None,
            random.randint(1, 16),
            round(duration / 60 * random.uniform(0.5, 1.5), 4)
        ))
        
        total_calls += 1
        
        if len(batch) >= BATCH_SIZE:
            cursor.executemany("""
                INSERT INTO Calls (
                    SubscriberID, CallStart, CallEnd, CalledNumber,
                    CallType, IsRoaming, RoamingZone, BaseStationID, CallCost
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, batch)
            batch = []
            
            if total_calls % COMMIT_INTERVAL == 0:
                conn.commit()

if batch:
    cursor.executemany("""
        INSERT INTO Calls (
            SubscriberID, CallStart, CallEnd, CalledNumber,
            CallType, IsRoaming, RoamingZone, BaseStationID, CallCost
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, batch)
    conn.commit()

elapsed = time.time() - start_time
print(f"\n   ✅ Создано звонков: {total_calls:,} за {elapsed/60:.2f} минут")

# =====================================================
# 4. ГЕНЕРАЦИЯ СООБЩЕНИЙ (5M)
# =====================================================
print("\n" + "=" * 70)
print(f"4. ГЕНЕРАЦИЯ СООБЩЕНИЙ ({SUBSCRIBER_COUNT * MESSAGES_PER_SUBSCRIBER:,} шт.)")
print("=" * 70)

total_messages = 0
batch = []
start_time = time.time()

for idx, (sub_id, act_date) in enumerate(subscribers):
    if idx % 50000 == 0 and idx > 0:
        elapsed = time.time() - start_time
        rate = total_messages / elapsed if elapsed > 0 else 0
        print(f"   Прогресс: {idx:,}/{len(subscribers):,} абонентов | Сообщений: {total_messages:,} ({total_messages/(SUBSCRIBER_COUNT*MESSAGES_PER_SUBSCRIBER)*100:.1f}%)")
    
    sub_start = max(act_date, end_date - timedelta(days=YEARS_OF_HISTORY * 365))
    
    for _ in range(MESSAGES_PER_SUBSCRIBER):
        send_time = random_date(sub_start, end_date)
        
        batch.append((
            sub_id,
            random.choice(['SMS', 'MMS']),
            random.choice(['Incoming', 'Outgoing']),
            random_phone(),
            fake.text(max_nb_chars=100),
            send_time,
            send_time + timedelta(seconds=random.randint(1, 30)) if random.random() > 0.1 else None,
            0,
            random.randint(1, 100),
            round(random.uniform(0.5, 3.0), 4)
        ))
        
        total_messages += 1
        
        if len(batch) >= BATCH_SIZE:
            cursor.executemany("""
                INSERT INTO Messages (
                    SubscriberID, MessageType, Direction, DestinationNumber,
                    MessageText, SendTime, DeliveryTime, IsRoaming,
                    MessageSizeKB, MessageCost
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, batch)
            batch = []

if batch:
    cursor.executemany("""
        INSERT INTO Messages (
            SubscriberID, MessageType, Direction, DestinationNumber,
            MessageText, SendTime, DeliveryTime, IsRoaming,
            MessageSizeKB, MessageCost
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, batch)
    conn.commit()

elapsed = time.time() - start_time
print(f"\n   ✅ Создано сообщений: {total_messages:,} за {elapsed/60:.2f} минут")

# =====================================================
# 5. ГЕНЕРАЦИЯ ИНТЕРНЕТ-СЕССИЙ (20M)
# =====================================================
print("\n" + "=" * 70)
print(f"5. ГЕНЕРАЦИЯ ИНТЕРНЕТ-СЕССИЙ ({SUBSCRIBER_COUNT * INTERNET_PER_SUBSCRIBER:,} шт.)")
print("=" * 70)

total_internet = 0
batch = []
start_time = time.time()

for idx, (sub_id, act_date) in enumerate(subscribers):
    if idx % 50000 == 0 and idx > 0:
        elapsed = time.time() - start_time
        rate = total_internet / elapsed if elapsed > 0 else 0
        print(f"   Прогресс: {idx:,}/{len(subscribers):,} абонентов | Сессий: {total_internet:,} ({total_internet/(SUBSCRIBER_COUNT*INTERNET_PER_SUBSCRIBER)*100:.1f}%)")
    
    sub_start = max(act_date, end_date - timedelta(days=YEARS_OF_HISTORY * 365))
    
    for _ in range(INTERNET_PER_SUBSCRIBER):
        session_start = random_date(sub_start, end_date)
        duration = random.randint(60, 3600)
        
        upload = random.randint(0, 500)
        download = random.randint(0, 2000)
        
        batch.append((
            sub_id,
            session_start,
            session_start + timedelta(seconds=duration),
            upload,
            download,
            random.choice(['internet', 'mms']),
            f"{random.randint(1,255)}.{random.randint(0,255)}.{random.randint(0,255)}.{random.randint(0,255)}",
            random.randint(1, 16),
            0,
            None,
            round((upload + download) / 1024 * random.uniform(0.1, 0.5), 4)
        ))
        
        total_internet += 1
        
        if len(batch) >= BATCH_SIZE:
            cursor.executemany("""
                INSERT INTO InternetSessions (
                    SubscriberID, SessionStart, SessionEnd, DataUploadMB,
                    DataDownloadMB, APN, IPAddress, BaseStationID,
                    IsRoaming, RoamingZone, SessionCost
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, batch)
            batch = []

if batch:
    cursor.executemany("""
        INSERT INTO InternetSessions (
            SubscriberID, SessionStart, SessionEnd, DataUploadMB,
            DataDownloadMB, APN, IPAddress, BaseStationID,
            IsRoaming, RoamingZone, SessionCost
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, batch)
    conn.commit()

elapsed = time.time() - start_time
print(f"\n   ✅ Создано интернет-сессий: {total_internet:,} за {elapsed/60:.2f} минут")

# =====================================================
# 6. ГЕНЕРАЦИЯ ПЛАТЕЖЕЙ (2M)
# =====================================================
print("\n" + "=" * 70)
print(f"6. ГЕНЕРАЦИЯ ПЛАТЕЖЕЙ ({SUBSCRIBER_COUNT * PAYMENTS_PER_SUBSCRIBER:,} шт.)")
print("=" * 70)

total_payments = 0
batch = []
start_time = time.time()

for idx, (sub_id, act_date) in enumerate(subscribers):
    if idx % 50000 == 0 and idx > 0:
        elapsed = time.time() - start_time
        rate = total_payments / elapsed if elapsed > 0 else 0
        print(f"   Прогресс: {idx:,}/{len(subscribers):,} абонентов | Платежей: {total_payments:,} ({total_payments/(SUBSCRIBER_COUNT*PAYMENTS_PER_SUBSCRIBER)*100:.1f}%)")
    
    sub_start = max(act_date, end_date - timedelta(days=YEARS_OF_HISTORY * 365))
    
    for _ in range(PAYMENTS_PER_SUBSCRIBER):
        batch.append((
            sub_id,
            random_date(sub_start, end_date),
            round(random.uniform(100, 2000), 2),
            random.randint(1, 6),
            f"TXN{random.randint(1000000000, 9999999999)}",
            random.choice(['Completed', 'Completed', 'Completed', 'Pending']),
            None
        ))
        
        total_payments += 1
        
        if len(batch) >= BATCH_SIZE:
            cursor.executemany("""
                INSERT INTO Payments (
                    SubscriberID, PaymentDate, Amount, PaymentMethodID,
                    TransactionID, PaymentStatus, Comment
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """, batch)
            batch = []

if batch:
    cursor.executemany("""
        INSERT INTO Payments (
            SubscriberID, PaymentDate, Amount, PaymentMethodID,
            TransactionID, PaymentStatus, Comment
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
    """, batch)
    conn.commit()

elapsed = time.time() - start_time
print(f"\n   ✅ Создано платежей: {total_payments:,} за {elapsed/60:.2f} минут")

# =====================================================
# 7. ФИНАЛЬНАЯ СТАТИСТИКА
# =====================================================
print("\n" + "=" * 70)
print("7. ФИНАЛЬНАЯ СТАТИСТИКА")
print("=" * 70)

cursor.execute("SELECT COUNT(*) FROM Subscribers")
print(f"   📱 Абонентов: {cursor.fetchone()[0]:,}")

cursor.execute("SELECT COUNT(*) FROM Calls")
print(f"   📞 Звонков: {cursor.fetchone()[0]:,}")

cursor.execute("SELECT COUNT(*) FROM Messages")
print(f"   💬 Сообщений: {cursor.fetchone()[0]:,}")

cursor.execute("SELECT COUNT(*) FROM InternetSessions")
print(f"   🌐 Интернет-сессий: {cursor.fetchone()[0]:,}")

cursor.execute("SELECT COUNT(*) FROM Payments")
print(f"   💰 Платежей: {cursor.fetchone()[0]:,}")

cursor.execute("""
    SELECT 
        SUM(CAST(Size AS BIGINT)) * 8 / 1024 AS SizeMB
    FROM sys.master_files
    WHERE database_id = DB_ID()
""")
size_mb = cursor.fetchone()[0]
print(f"\n   💾 Размер БД: {size_mb:.2f} MB ({size_mb/1024:.2f} GB)")

cursor.close()
conn.close()

total_time = time.time() - start_total
print("\n" + "=" * 70)
print("✅ ГЕНЕРАЦИЯ ЗАВЕРШЕНА УСПЕШНО!")
print(f"⏱️  Общее время: {total_time/60:.2f} минут")
print("=" * 70)

print("\n📋 ДОСТИГНУТЫЕ ОБЪЁМЫ:")
print(f"   Абоненты: {SUBSCRIBER_COUNT:,} / 1,000,000 ✅")
print(f"   Звонки: {SUBSCRIBER_COUNT * CALLS_PER_SUBSCRIBER:,} / 10,000,000 ✅")
print(f"   Сообщения: {SUBSCRIBER_COUNT * MESSAGES_PER_SUBSCRIBER:,} / 5,000,000 ✅")
print(f"   Интернет: {SUBSCRIBER_COUNT * INTERNET_PER_SUBSCRIBER:,} / 20,000,000 ✅")
print(f"   Платежи: {SUBSCRIBER_COUNT * PAYMENTS_PER_SUBSCRIBER:,} / 2,000,000 ✅")
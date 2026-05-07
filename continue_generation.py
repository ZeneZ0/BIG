# continue_generation.py
# Догенерация недостающих данных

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
PHONE_CODES = ['903', '905', '906', '909', '910', '915', '916', '917', '919']

# Целевые объёмы
TARGET_MESSAGES = 5_000_000
TARGET_INTERNET = 20_000_000
TARGET_PAYMENTS = 2_000_000

BATCH_SIZE = 10000

def random_date(start, end):
    if start >= end:
        return start
    days = (end - start).days
    return start + timedelta(days=random.randint(0, days))

def random_phone():
    code = random.choice(PHONE_CODES)
    return f"7{code}{random.randint(1000000, 9999999)}"

print("=" * 60)
print("ДОГЕНЕРАЦИЯ ДАННЫХ")
print("=" * 60)

conn = pyodbc.connect(CONNECTION_STRING)
cursor = conn.cursor()

# Получаем текущее количество
cursor.execute("SELECT COUNT(*) FROM Messages")
current_messages = cursor.fetchone()[0]
cursor.execute("SELECT COUNT(*) FROM InternetSessions")
current_internet = cursor.fetchone()[0]
cursor.execute("SELECT COUNT(*) FROM Payments")
current_payments = cursor.fetchone()[0]

print(f"\nТекущее состояние:")
print(f"  Сообщений: {current_messages:,} / {TARGET_MESSAGES:,}")
print(f"  Интернет: {current_internet:,} / {TARGET_INTERNET:,}")
print(f"  Платежей: {current_payments:,} / {TARGET_PAYMENTS:,}")

# Получаем всех абонентов
cursor.execute("SELECT SubscriberID, ActivationDate FROM Subscribers")
subscribers = cursor.fetchall()
print(f"\nЗагружено абонентов: {len(subscribers):,}")

end_date = datetime(2025, 3, 31)
start_date = end_date - timedelta(days=365 * 5)

# =====================================================
# ДОГЕНЕРАЦИЯ СООБЩЕНИЙ (до 5M)
# =====================================================
if current_messages < TARGET_MESSAGES:
    needed = TARGET_MESSAGES - current_messages
    print(f"\n📱 Догенерация сообщений: нужно {needed:,} шт.")
    
    total = 0
    batch = []
    
    for sub_id, act_date in subscribers:
        needed_per_user = needed // len(subscribers) + 1
        for _ in range(needed_per_user):
            if total >= needed:
                break
            
            send_time = random_date(act_date, end_date)
            batch.append((
                sub_id,
                random.choice(['SMS', 'MMS']),
                random.choice(['Incoming', 'Outgoing']),
                random_phone(),
                fake.text(max_nb_chars=100),
                send_time,
                None,
                0,
                random.randint(1, 100),
                round(random.uniform(0.5, 3.0), 4)
            ))
            total += 1
            
            if len(batch) >= BATCH_SIZE:
                cursor.executemany("""
                    INSERT INTO Messages (SubscriberID, MessageType, Direction, DestinationNumber, MessageText, SendTime, DeliveryTime, IsRoaming, MessageSizeKB, MessageCost)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, batch)
                conn.commit()
                batch = []
                print(f"    Сообщений добавлено: {total:,}/{needed:,}")
        
        if total >= needed:
            break
    
    if batch:
        cursor.executemany("""
            INSERT INTO Messages (SubscriberID, MessageType, Direction, DestinationNumber, MessageText, SendTime, DeliveryTime, IsRoaming, MessageSizeKB, MessageCost)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, batch)
        conn.commit()
    
    print(f"  ✅ Добавлено сообщений: {total:,}")

# =====================================================
# ДОГЕНЕРАЦИЯ ИНТЕРНЕТ-СЕССИЙ (до 20M)
# =====================================================
if current_internet < TARGET_INTERNET:
    needed = TARGET_INTERNET - current_internet
    print(f"\n🌐 Догенерация интернет-сессий: нужно {needed:,} шт.")
    
    total = 0
    batch = []
    
    for sub_id, act_date in subscribers:
        needed_per_user = needed // len(subscribers) + 1
        for _ in range(needed_per_user):
            if total >= needed:
                break
            
            session_start = random_date(act_date, end_date)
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
            total += 1
            
            if len(batch) >= BATCH_SIZE:
                cursor.executemany("""
                    INSERT INTO InternetSessions (SubscriberID, SessionStart, SessionEnd, DataUploadMB, DataDownloadMB, APN, IPAddress, BaseStationID, IsRoaming, RoamingZone, SessionCost)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, batch)
                conn.commit()
                batch = []
                print(f"    Сессий добавлено: {total:,}/{needed:,}")
        
        if total >= needed:
            break
    
    if batch:
        cursor.executemany("""
            INSERT INTO InternetSessions (SubscriberID, SessionStart, SessionEnd, DataUploadMB, DataDownloadMB, APN, IPAddress, BaseStationID, IsRoaming, RoamingZone, SessionCost)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, batch)
        conn.commit()
    
    print(f"  ✅ Добавлено сессий: {total:,}")

# =====================================================
# ДОГЕНЕРАЦИЯ ПЛАТЕЖЕЙ (до 2M)
# =====================================================
if current_payments < TARGET_PAYMENTS:
    needed = TARGET_PAYMENTS - current_payments
    print(f"\n💰 Догенерация платежей: нужно {needed:,} шт.")
    
    total = 0
    batch = []
    
    for sub_id, act_date in subscribers:
        needed_per_user = needed // len(subscribers) + 1
        for _ in range(needed_per_user):
            if total >= needed:
                break
            
            batch.append((
                sub_id,
                random_date(act_date, end_date),
                round(random.uniform(100, 2000), 2),
                random.randint(1, 6),
                f"TXN{random.randint(1000000000, 9999999999)}",
                'Completed',
                None
            ))
            total += 1
            
            if len(batch) >= BATCH_SIZE:
                cursor.executemany("""
                    INSERT INTO Payments (SubscriberID, PaymentDate, Amount, PaymentMethodID, TransactionID, PaymentStatus, Comment)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, batch)
                conn.commit()
                batch = []
                print(f"    Платежей добавлено: {total:,}/{needed:,}")
        
        if total >= needed:
            break
    
    if batch:
        cursor.executemany("""
            INSERT INTO Payments (SubscriberID, PaymentDate, Amount, PaymentMethodID, TransactionID, PaymentStatus, Comment)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, batch)
        conn.commit()
    
    print(f"  ✅ Добавлено платежей: {total:,}")

# =====================================================
# ФИНАЛЬНАЯ СТАТИСТИКА
# =====================================================
print("\n" + "=" * 60)
print("ФИНАЛЬНАЯ СТАТИСТИКА")
print("=" * 60)

cursor.execute("SELECT COUNT(*) FROM Subscribers")
print(f"  Subscribers: {cursor.fetchone()[0]:,}")

cursor.execute("SELECT COUNT(*) FROM Calls")
print(f"  Calls: {cursor.fetchone()[0]:,}")

cursor.execute("SELECT COUNT(*) FROM Messages")
print(f"  Messages: {cursor.fetchone()[0]:,}")

cursor.execute("SELECT COUNT(*) FROM InternetSessions")
print(f"  InternetSessions: {cursor.fetchone()[0]:,}")

cursor.execute("SELECT COUNT(*) FROM Payments")
print(f"  Payments: {cursor.fetchone()[0]:,}")

cursor.close()
conn.close()

print("\n✅ ДОГЕНЕРАЦИЯ ЗАВЕРШЕНА!")
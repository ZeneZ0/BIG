# check_data.py
# Скрипт для проверки сгенерированных данных

import pyodbc
from datetime import datetime

CONNECTION_STRING = (
    "DRIVER={ODBC Driver 17 for SQL Server};"
    r"SERVER=localhost\SQLEXPRESS;"
    "DATABASE=MobileOperator;"
    "Trusted_Connection=yes;"
)

def print_section(title):
    """Печать раздела"""
    print("\n" + "=" * 60)
    print(f" {title}")
    print("=" * 60)

def main():
    print("=" * 60)
    print(f" ПРОВЕРКА ДАННЫХ")
    print(f" Дата: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)
    
    try:
        conn = pyodbc.connect(CONNECTION_STRING)
        cursor = conn.cursor()
        
        # 1. Количество записей
        print_section("КОЛИЧЕСТВО ЗАПИСЕЙ")
        
        cursor.execute("SELECT COUNT(*) FROM Subscribers")
        subscribers = cursor.fetchone()[0]
        print(f"   Subscribers:       {subscribers:,}")
        
        cursor.execute("SELECT COUNT(*) FROM Calls")
        calls = cursor.fetchone()[0]
        print(f"   Calls:             {calls:,}")
        
        cursor.execute("SELECT COUNT(*) FROM Messages")
        messages = cursor.fetchone()[0]
        print(f"   Messages:          {messages:,}")
        
        cursor.execute("SELECT COUNT(*) FROM InternetSessions")
        internet = cursor.fetchone()[0]
        print(f"   InternetSessions:  {internet:,}")
        
        cursor.execute("SELECT COUNT(*) FROM Payments")
        payments = cursor.fetchone()[0]
        print(f"   Payments:          {payments:,}")
        
        # 2. Примеры данных
        print_section("ПРИМЕРЫ ДАННЫХ (первые 5 записей)")
        
        print("\n--- Абоненты ---")
        cursor.execute("""
            SELECT TOP 5 SubscriberID, PhoneNumber, FirstName, LastName, CurrentBalance 
            FROM Subscribers
        """)
        for row in cursor.fetchall():
            print(f"   {row[0]}: {row[1]} - {row[2]} {row[3]}, баланс: {row[4]}")
        
        print("\n--- Звонки ---")
        cursor.execute("""
            SELECT TOP 5 CallID, SubscriberID, CallStart, DurationSeconds, CallCost 
            FROM Calls
        """)
        for row in cursor.fetchall():
            print(f"   {row[0]}: абонент {row[1]}, {row[2]}, {row[3]} сек, {row[4]} руб")
        
        print("\n--- Сообщения ---")
        cursor.execute("""
            SELECT TOP 5 MessageID, SubscriberID, MessageType, SendTime 
            FROM Messages
        """)
        for row in cursor.fetchall():
            print(f"   {row[0]}: абонент {row[1]}, {row[2]}, {row[3]}")
        
        print("\n--- Интернет-сессии ---")
        cursor.execute("""
            SELECT TOP 5 SessionID, SubscriberID, SessionStart, TotalDataMB, SessionCost 
            FROM InternetSessions
        """)
        for row in cursor.fetchall():
            print(f"   {row[0]}: абонент {row[1]}, {row[2]}, {row[3]} MB, {row[4]} руб")
        
        print("\n--- Платежи ---")
        cursor.execute("""
            SELECT TOP 5 PaymentID, SubscriberID, PaymentDate, Amount, PaymentStatus 
            FROM Payments
        """)
        for row in cursor.fetchall():
            print(f"   {row[0]}: абонент {row[1]}, {row[2]}, {row[3]} руб, {row[4]}")
        
        # 3. Проверка достижения целей
        print_section("ПРОВЕРКА ЦЕЛЕВЫХ ОБЪЁМОВ")
        
        targets = [
            ("Абоненты", subscribers, 1_000_000),
            ("Звонки", calls, 10_000_000),
            ("Сообщения", messages, 5_000_000),
            ("Интернет-сессии", internet, 20_000_000),
            ("Платежи", payments, 2_000_000),
        ]
        
        for name, current, target in targets:
            percent = (current / target) * 100 if target > 0 else 0
            status = "✅" if current >= target else "🔄"
            print(f"   {name:15} : {current:>12,} / {target:>12,} ({percent:>5.1f}%) {status}")
        
        # 4. Размер базы данных
        print_section("РАЗМЕР БАЗЫ ДАННЫХ")
        
        cursor.execute("""
            SELECT 
                SUM(CAST(Size AS BIGINT)) * 8 / 1024 AS SizeMB
            FROM sys.master_files
            WHERE database_id = DB_ID()
        """)
        size_mb = cursor.fetchone()[0]
        print(f"   Размер БД: {size_mb:.2f} MB ({size_mb/1024:.2f} GB)")
        
        # 5. Дополнительная статистика
        print_section("ДОПОЛНИТЕЛЬНАЯ СТАТИСТИКА")
        
        cursor.execute("SELECT MIN(ActivationDate), MAX(ActivationDate) FROM Subscribers")
        min_date, max_date = cursor.fetchone()
        print(f"   Период активации абонентов: {min_date} - {max_date}")
        
        cursor.execute("SELECT MIN(CallStart), MAX(CallStart) FROM Calls")
        min_date, max_date = cursor.fetchone()
        print(f"   Период звонков: {min_date} - {max_date}")
        
        cursor.execute("SELECT SUM(Amount), AVG(Amount) FROM Payments")
        total, avg = cursor.fetchone()
        print(f"   Общая сумма платежей: {total:,.2f} руб")
        print(f"   Средний платёж: {avg:.2f} руб")
        
        cursor.close()
        conn.close()
        
        print("\n" + "=" * 60)
        print(" ✅ ПРОВЕРКА ЗАВЕРШЕНА")
        print("=" * 60)
        
    except Exception as e:
        print(f"\n❌ ОШИБКА: {e}")

if __name__ == "__main__":
    main()
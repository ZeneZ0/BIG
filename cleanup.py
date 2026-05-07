# cleanup.py
# Скрипт для полной очистки всех таблиц

import pyodbc

CONNECTION_STRING = (
    "DRIVER={ODBC Driver 17 for SQL Server};"
    r"SERVER=localhost\SQLEXPRESS;"
    "DATABASE=MobileOperator;"
    "Trusted_Connection=yes;"
)

def cleanup():
    print("=" * 60)
    print("ОЧИСТКА БАЗЫ ДАННЫХ")
    print("=" * 60)
    
    try:
        conn = pyodbc.connect(CONNECTION_STRING)
        cursor = conn.cursor()
        
        # Получаем количество записей до очистки
        print("\n1. Проверка текущего состояния...")
        
        cursor.execute("SELECT COUNT(*) FROM Subscribers")
        subscribers_count = cursor.fetchone()[0]
        print(f"   Абонентов: {subscribers_count:,}")
        
        cursor.execute("SELECT COUNT(*) FROM Calls")
        calls_count = cursor.fetchone()[0]
        print(f"   Звонков: {calls_count:,}")
        
        cursor.execute("SELECT COUNT(*) FROM Messages")
        messages_count = cursor.fetchone()[0]
        print(f"   Сообщений: {messages_count:,}")
        
        cursor.execute("SELECT COUNT(*) FROM InternetSessions")
        internet_count = cursor.fetchone()[0]
        print(f"   Интернет-сессий: {internet_count:,}")
        
        cursor.execute("SELECT COUNT(*) FROM Payments")
        payments_count = cursor.fetchone()[0]
        print(f"   Платежей: {payments_count:,}")
        
        cursor.execute("SELECT COUNT(*) FROM BalanceHistory")
        balance_count = cursor.fetchone()[0]
        print(f"   История баланса: {balance_count:,}")
        
        # Очистка таблиц в правильном порядке (сначала дочерние)
        print("\n2. Очистка таблиц...")
        
        print("   - Очистка Calls...")
        cursor.execute("DELETE FROM Calls")
        
        print("   - Очистка Messages...")
        cursor.execute("DELETE FROM Messages")
        
        print("   - Очистка InternetSessions...")
        cursor.execute("DELETE FROM InternetSessions")
        
        print("   - Очистка Payments...")
        cursor.execute("DELETE FROM Payments")
        
        print("   - Очистка BalanceHistory...")
        cursor.execute("DELETE FROM BalanceHistory")
        
        print("   - Очистка Subscribers...")
        cursor.execute("DELETE FROM Subscribers")
        
        # Сброс счетчиков IDENTITY
        print("\n3. Сброс счетчиков...")
        cursor.execute("DBCC CHECKIDENT ('Subscribers', RESEED, 0)")
        cursor.execute("DBCC CHECKIDENT ('Calls', RESEED, 0)")
        cursor.execute("DBCC CHECKIDENT ('Messages', RESEED, 0)")
        cursor.execute("DBCC CHECKIDENT ('InternetSessions', RESEED, 0)")
        cursor.execute("DBCC CHECKIDENT ('Payments', RESEED, 0)")
        cursor.execute("DBCC CHECKIDENT ('BalanceHistory', RESEED, 0)")
        
        conn.commit()
        
        # Проверка после очистки
        print("\n4. Проверка после очистки...")
        
        cursor.execute("SELECT COUNT(*) FROM Subscribers")
        print(f"   Абонентов: {cursor.fetchone()[0]}")
        
        cursor.execute("SELECT COUNT(*) FROM Calls")
        print(f"   Звонков: {cursor.fetchone()[0]}")
        
        cursor.execute("SELECT COUNT(*) FROM Messages")
        print(f"   Сообщений: {cursor.fetchone()[0]}")
        
        cursor.execute("SELECT COUNT(*) FROM InternetSessions")
        print(f"   Интернет-сессий: {cursor.fetchone()[0]}")
        
        cursor.execute("SELECT COUNT(*) FROM Payments")
        print(f"   Платежей: {cursor.fetchone()[0]}")
        
        cursor.execute("SELECT COUNT(*) FROM BalanceHistory")
        print(f"   История баланса: {cursor.fetchone()[0]}")
        
        cursor.close()
        conn.close()
        
        print("\n" + "=" * 60)
        print("✅ БАЗА ДАННЫХ ПОЛНОСТЬЮ ОЧИЩЕНА!")
        print("=" * 60)
        
    except Exception as e:
        print(f"\n❌ Ошибка: {e}")

def cleanup_keep_subscribers():
    """Очистка только дочерних таблиц, абоненты остаются"""
    print("=" * 60)
    print("ОЧИСТКА ДОЧЕРНИХ ТАБЛИЦ (абоненты остаются)")
    print("=" * 60)
    
    try:
        conn = pyodbc.connect(CONNECTION_STRING)
        cursor = conn.cursor()
        
        print("\n1. Проверка текущего состояния...")
        cursor.execute("SELECT COUNT(*) FROM Subscribers")
        print(f"   Абонентов: {cursor.fetchone()[0]:,}")
        
        cursor.execute("SELECT COUNT(*) FROM Calls")
        calls = cursor.fetchone()[0]
        print(f"   Звонков: {calls:,}")
        
        cursor.execute("SELECT COUNT(*) FROM Messages")
        messages = cursor.fetchone()[0]
        print(f"   Сообщений: {messages:,}")
        
        print("\n2. Очистка...")
        cursor.execute("DELETE FROM Calls")
        cursor.execute("DELETE FROM Messages")
        cursor.execute("DELETE FROM InternetSessions")
        cursor.execute("DELETE FROM Payments")
        cursor.execute("DELETE FROM BalanceHistory")
        
        cursor.execute("DBCC CHECKIDENT ('Calls', RESEED, 0)")
        cursor.execute("DBCC CHECKIDENT ('Messages', RESEED, 0)")
        cursor.execute("DBCC CHECKIDENT ('InternetSessions', RESEED, 0)")
        cursor.execute("DBCC CHECKIDENT ('Payments', RESEED, 0)")
        cursor.execute("DBCC CHECKIDENT ('BalanceHistory', RESEED, 0)")
        
        conn.commit()
        
        print(f"   ✅ Удалено звонков: {calls:,}")
        print(f"   ✅ Удалено сообщений: {messages:,}")
        
        cursor.close()
        conn.close()
        
        print("\n✅ ДОЧЕРНИЕ ТАБЛИЦЫ ОЧИЩЕНЫ!")
        
    except Exception as e:
        print(f"\n❌ Ошибка: {e}")

if __name__ == "__main__":
    print("ВЫБЕРИТЕ ДЕЙСТВИЕ:")
    print("1. Полная очистка (все таблицы, включая абонентов)")
    print("2. Частичная очистка (только звонки, сообщения, платежи, абоненты остаются)")
    
    choice = input("\nВаш выбор (1 или 2): ").strip()
    
    if choice == "1":
        cleanup()
    elif choice == "2":
        cleanup_keep_subscribers()
    else:
        print("Неверный выбор. Завершение.")
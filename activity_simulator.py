# activity_simulator.py
# Симулятор активности пользователей для мобильного оператора
# Моделирует работу большого числа пользователей с базой данных

import asyncio
import aioodbc
import random
import time
from datetime import datetime, timedelta
from faker import Faker
import logging
from typing import List, Dict, Any
# -*- coding: utf-8 -*-
import sys
import io

# Принудительная установка UTF-8 для вывода
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

# =====================================================
# НАСТРОЙКИ
# =====================================================

CONNECTION_STRING = (
    "DRIVER={ODBC Driver 17 for SQL Server};"
    r"SERVER=localhost\SQLEXPRESS;"
    "DATABASE=MobileOperator;"
    "Trusted_Connection=yes;"
)

# Конфигурация симулятора
SIMULATOR_CONFIG = {
    'num_workers': 15,                    # Количество параллельных воркеров
    'max_queries_per_second': 200,        # Максимум запросов в секунду
    'run_duration_minutes': 60,           # Время работы (0 = бесконечно)
    'log_level': 'INFO',                  # DEBUG, INFO, WARNING
}

# Телефонные коды
PHONE_CODES = ['903', '905', '906', '909', '910', '915', '916', '917', '919']

fake = Faker('ru_RU')

# Настройка логирования
logging.basicConfig(
    level=getattr(logging, SIMULATOR_CONFIG['log_level']),
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('simulator.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# =====================================================
# ПУЛ ЗАПРОСОВ (15+ CRUD операций)
# =====================================================

class QueryPool:
    """Пул запросов с разной частотой выполнения"""
    
    def __init__(self):
        self.queries = []
        self.total_weight = 0
        self.stats = {}
    
    def add_query(self, name: str, sql: str, query_type: str, frequency: int, param_generator):
        """Добавление запроса в пул"""
        self.queries.append({
            'name': name,
            'sql': sql,
            'type': query_type,
            'frequency': frequency,
            'params': param_generator
        })
        self.total_weight += frequency
        self.stats[name] = {'executed': 0, 'errors': 0, 'total_time': 0}
    
    def get_random_query(self):
        """Выбор случайного запроса с учётом частоты"""
        r = random.randint(1, self.total_weight)
        current = 0
        for query in self.queries:
            current += query['frequency']
            if r <= current:
                return query
        return self.queries[0]
    
    def record_execution(self, name: str, duration: float, error: bool = False):
        """Запись статистики выполнения"""
        self.stats[name]['executed'] += 1
        self.stats[name]['total_time'] += duration
        if error:
            self.stats[name]['errors'] += 1
    
    def get_stats(self):
        """Получение статистики"""
        return self.stats


async def load_real_subscriber_ids():
    """Загрузка реальных ID абонентов из базы данных"""
    try:
        conn = await aioodbc.connect(dsn=CONNECTION_STRING)
        cursor = await conn.cursor()
        await cursor.execute("SELECT SubscriberID FROM Subscribers")
        rows = await cursor.fetchall()
        real_ids = [row[0] for row in rows]
        await cursor.close()
        await conn.close()
        logger.info(f"Загружено реальных ID абонентов: {len(real_ids)}")
        return real_ids
    except Exception as e:
        logger.error(f"Ошибка загрузки ID: {e}")
        return list(range(1, 1000001))


def create_query_pool(real_ids=None) -> QueryPool:
    """Создание пула запросов с реальными ID"""
    pool = QueryPool()
    
    # Если нет реальных ID, используем диапазон
    if not real_ids:
        real_ids = list(range(1, 1000001))
    
    # =============================================
    # SELECT запросы (высокая селективность)
    # =============================================
    
    # 1. Информация об абоненте (высокая частота)
    pool.add_query(
        name="get_subscriber_info",
        sql="SELECT SubscriberID, PhoneNumber, FirstName, LastName, CurrentBalance, TariffID FROM Subscribers WHERE SubscriberID = ?",
        query_type="SELECT",
        frequency=100,
        param_generator=lambda: [random.choice(real_ids)]
    )
    
    # 2. Последние 10 звонков абонента
    pool.add_query(
        name="get_last_calls",
        sql="SELECT TOP 10 CallStart, DurationSeconds, CalledNumber, CallType, CallCost FROM Calls WHERE SubscriberID = ? ORDER BY CallStart DESC",
        query_type="SELECT",
        frequency=80,
        param_generator=lambda: [random.choice(real_ids)]
    )
    
    # 3. Баланс абонента
    pool.add_query(
        name="get_balance",
        sql="SELECT CurrentBalance FROM Subscribers WHERE SubscriberID = ?",
        query_type="SELECT",
        frequency=90,
        param_generator=lambda: [random.choice(real_ids)]
    )
    
    # 4. Детали платежей абонента
    pool.add_query(
        name="get_payments",
        sql="SELECT TOP 5 PaymentDate, Amount, PaymentStatus FROM Payments WHERE SubscriberID = ? ORDER BY PaymentDate DESC",
        query_type="SELECT",
        frequency=50,
        param_generator=lambda: [random.choice(real_ids)]
    )
    
    # 5. Статистика трафика за месяц
    pool.add_query(
        name="get_monthly_traffic",
        sql="""
            SELECT SUM(TotalDataMB) as TotalTrafficMB, COUNT(*) as SessionsCount 
            FROM InternetSessions 
            WHERE SubscriberID = ? AND SessionStart >= DATEADD(MONTH, -1, GETDATE())
        """,
        query_type="SELECT",
        frequency=40,
        param_generator=lambda: [random.choice(real_ids)]
    )
    
    # 6. Топ-5 часто звонимых номеров
    pool.add_query(
        name="get_top_called_numbers",
        sql="""
            SELECT TOP 5 CalledNumber, COUNT(*) as CallCount 
            FROM Calls 
            WHERE SubscriberID = ? 
            GROUP BY CalledNumber 
            ORDER BY CallCount DESC
        """,
        query_type="SELECT",
        frequency=30,
        param_generator=lambda: [random.choice(real_ids)]
    )
    
    # 7. Расходы абонента за период
    pool.add_query(
        name="get_expenses",
        sql="""
            SELECT 
                ISNULL(SUM(CallCost), 0) as CallsCost,
                ISNULL(SUM(MessageCost), 0) as MessagesCost,
                ISNULL(SUM(SessionCost), 0) as InternetCost
            FROM Subscribers s
            LEFT JOIN Calls c ON s.SubscriberID = c.SubscriberID AND c.CallStart >= DATEADD(MONTH, -1, GETDATE())
            LEFT JOIN Messages m ON s.SubscriberID = m.SubscriberID AND m.SendTime >= DATEADD(MONTH, -1, GETDATE())
            LEFT JOIN InternetSessions i ON s.SubscriberID = i.SubscriberID AND i.SessionStart >= DATEADD(MONTH, -1, GETDATE())
            WHERE s.SubscriberID = ?
        """,
        query_type="SELECT",
        frequency=35,
        param_generator=lambda: [random.choice(real_ids)]
    )
    
    # 8. Проверка активности абонента
    pool.add_query(
        name="check_activity",
        sql="""
            SELECT 
                CASE WHEN EXISTS(SELECT 1 FROM Calls WHERE SubscriberID = ? AND CallStart >= DATEADD(DAY, -7, GETDATE())) THEN 1 ELSE 0 END as HasCalls,
                CASE WHEN EXISTS(SELECT 1 FROM Messages WHERE SubscriberID = ? AND SendTime >= DATEADD(DAY, -7, GETDATE())) THEN 1 ELSE 0 END as HasMessages,
                CASE WHEN EXISTS(SELECT 1 FROM InternetSessions WHERE SubscriberID = ? AND SessionStart >= DATEADD(DAY, -7, GETDATE())) THEN 1 ELSE 0 END as HasInternet
        """,
        query_type="SELECT",
        frequency=60,
        param_generator=lambda: [random.choice(real_ids), random.choice(real_ids), random.choice(real_ids)]
    )
    
    # 9. Аналитика по часам (для администратора)
    pool.add_query(
        name="get_hourly_stats",
        sql="""
            SELECT 
                DATEPART(HOUR, CallStart) as Hour,
                COUNT(*) as CallsCount
            FROM Calls
            WHERE CallStart >= DATEADD(DAY, -1, GETDATE())
            GROUP BY DATEPART(HOUR, CallStart)
            ORDER BY Hour
        """,
        query_type="SELECT",
        frequency=10,
        param_generator=lambda: []
    )
    
    # 10. Общая статистика по тарифам
    pool.add_query(
        name="get_tariff_stats",
        sql="""
            SELECT 
                t.TariffName,
                COUNT(s.SubscriberID) as SubscriberCount,
                AVG(s.CurrentBalance) as AvgBalance
            FROM Tariffs t
            LEFT JOIN Subscribers s ON t.TariffID = s.TariffID
            GROUP BY t.TariffID, t.TariffName
        """,
        query_type="SELECT",
        frequency=5,
        param_generator=lambda: []
    )
    
    # =============================================
    # INSERT запросы
    # =============================================
    
    # 11. Новый звонок
    pool.add_query(
        name="insert_call",
        sql="""
            INSERT INTO Calls (SubscriberID, CallStart, CallEnd, CalledNumber, CallType, IsRoaming, BaseStationID, CallCost)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        query_type="INSERT",
        frequency=70,
        param_generator=lambda: [
            random.choice(real_ids),
            datetime.now(),
            datetime.now() + timedelta(seconds=random.randint(10, 600)),
            f"7{random.choice(PHONE_CODES)}{random.randint(1000000, 9999999)}",
            random.choice(['Incoming', 'Outgoing']),
            0,
            random.randint(1, 16),
            round(random.uniform(1, 50), 2)
        ]
    )
    
    # 12. Новое сообщение
    pool.add_query(
        name="insert_message",
        sql="""
            INSERT INTO Messages (SubscriberID, MessageType, Direction, DestinationNumber, MessageText, SendTime, MessageSizeKB, MessageCost)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        query_type="INSERT",
        frequency=50,
        param_generator=lambda: [
            random.choice(real_ids),
            random.choice(['SMS', 'MMS']),
            random.choice(['Incoming', 'Outgoing']),
            f"7{random.choice(PHONE_CODES)}{random.randint(1000000, 9999999)}",
            fake.text(max_nb_chars=100),
            datetime.now(),
            random.randint(1, 100),
            round(random.uniform(0.5, 5), 2)
        ]
    )
    
    # 13. Новая интернет-сессия
    pool.add_query(
        name="insert_internet_session",
        sql="""
            INSERT INTO InternetSessions (SubscriberID, SessionStart, SessionEnd, DataUploadMB, DataDownloadMB, APN, IPAddress, BaseStationID, SessionCost)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        query_type="INSERT",
        frequency=60,
        param_generator=lambda: [
            random.choice(real_ids),
            datetime.now(),
            datetime.now() + timedelta(seconds=random.randint(60, 3600)),
            random.randint(0, 500),
            random.randint(0, 2000),
            random.choice(['internet', 'mms']),
            f"{random.randint(1,255)}.{random.randint(0,255)}.{random.randint(0,255)}.{random.randint(0,255)}",
            random.randint(1, 16),
            round(random.uniform(1, 100), 2)
        ]
    )
    
    # 14. Новый платёж
    pool.add_query(
        name="insert_payment",
        sql="""
            INSERT INTO Payments (SubscriberID, PaymentDate, Amount, PaymentMethodID, TransactionID, PaymentStatus)
            VALUES (?, ?, ?, ?, ?, ?)
        """,
        query_type="INSERT",
        frequency=20,
        param_generator=lambda: [
            random.choice(real_ids),
            datetime.now(),
            round(random.uniform(100, 2000), 2),
            random.randint(1, 6),
            f"TXN{random.randint(1000000000, 9999999999)}",
            'Completed'
        ]
    )
    
    # =============================================
    # UPDATE запросы
    # =============================================
    
    # 15. Смена тарифа
    pool.add_query(
        name="update_tariff",
        sql="UPDATE Subscribers SET TariffID = ?, UpdatedAt = GETDATE() WHERE SubscriberID = ?",
        query_type="UPDATE",
        frequency=10,
        param_generator=lambda: [random.randint(1, 6), random.choice(real_ids)]
    )
    
    # 16. Обновление баланса
    pool.add_query(
        name="update_balance",
        sql="UPDATE Subscribers SET CurrentBalance = CurrentBalance + ? WHERE SubscriberID = ?",
        query_type="UPDATE",
        frequency=25,
        param_generator=lambda: [round(random.uniform(-50, 100), 2), random.choice(real_ids)]
    )
    
    # =============================================
    # DELETE запросы (редко)
    # =============================================
    
    # 17. Удаление старых сообщений
    pool.add_query(
        name="delete_old_messages",
        sql="DELETE FROM Messages WHERE SendTime < DATEADD(YEAR, -1, GETDATE()) AND SubscriberID = ?",
        query_type="DELETE",
        frequency=3,
        param_generator=lambda: [random.choice(real_ids)]
    )
    
    # 18. Удаление старых звонков
    pool.add_query(
        name="delete_old_calls",
        sql="DELETE FROM Calls WHERE CallStart < DATEADD(YEAR, -2, GETDATE()) AND SubscriberID = ?",
        query_type="DELETE",
        frequency=2,
        param_generator=lambda: [random.choice(real_ids)]
    )
    
    logger.info(f"Создан пул из {len(pool.queries)} запросов")
    return pool


# =====================================================
# ВОРКЕР (имитирует одного пользователя)
# =====================================================

class UserWorker:
    """Воркер, имитирующий активность одного пользователя"""
    
    def __init__(self, worker_id: int, query_pool: QueryPool, rate_limiter):
        self.worker_id = worker_id
        self.query_pool = query_pool
        self.rate_limiter = rate_limiter
        self.running = True
        self.request_count = 0
    
    async def execute_query(self, cursor, query: Dict):
        """Выполнение одного запроса"""
        start_time = time.time()
        error = False
        
        try:
            params = query['params']()
            await cursor.execute(query['sql'], params)
            
            # Для SELECT запросов получаем результаты
            if query['type'] == 'SELECT':
                rows = await cursor.fetchall()
                row_count = len(rows)
                # Логируем только для редких запросов
                if random.random() < 0.01:  # 1% запросов логируем
                    logger.debug(f"Worker {self.worker_id}: {query['name']} вернул {row_count} строк")
            
            await cursor.commit()
            
        except Exception as e:
            error = True
            logger.error(f"Worker {self.worker_id}: Ошибка в {query['name']} - {e}")
        
        duration = time.time() - start_time
        self.query_pool.record_execution(query['name'], duration, error)
        
        # Задержка между запросами (симуляция реального пользователя)
        await asyncio.sleep(random.uniform(0.1, 1.0))
        
        return not error
    
    async def run(self):
        """Основной цикл воркера"""
        logger.info(f"Worker {self.worker_id} запущен")
        
        while self.running:
            try:
                # Выбираем случайный запрос с учётом частоты
                query = self.query_pool.get_random_query()
                
                # Проверяем лимит запросов
                await self.rate_limiter.wait()
                
                # Подключаемся к БД
                conn = await aioodbc.connect(dsn=CONNECTION_STRING)
                cursor = await conn.cursor()
                
                # Выполняем запрос
                await self.execute_query(cursor, query)
                
                await cursor.close()
                await conn.close()
                
                self.request_count += 1
                
            except Exception as e:
                logger.error(f"Worker {self.worker_id}: Критическая ошибка - {e}")
                await asyncio.sleep(1)
    
    def stop(self):
        """Остановка воркера"""
        self.running = False
        logger.info(f"Worker {self.worker_id} остановлен. Выполнено запросов: {self.request_count}")


# =====================================================
# ЛИМИТЕР ЗАПРОСОВ
# =====================================================

class RateLimiter:
    """Ограничитель частоты запросов"""
    
    def __init__(self, max_queries_per_second: int):
        self.max_queries_per_second = max_queries_per_second
        self.min_interval = 1.0 / max_queries_per_second
        self.last_request_time = 0
    
    async def wait(self):
        """Ожидание перед следующим запросом"""
        now = time.time()
        time_since_last = now - self.last_request_time
        if time_since_last < self.min_interval:
            await asyncio.sleep(self.min_interval - time_since_last)
        self.last_request_time = time.time()


# =====================================================
# МОНИТОР СТАТИСТИКИ
# =====================================================

class StatisticsMonitor:
    """Мониторинг статистики выполнения запросов"""
    
    def __init__(self, query_pool: QueryPool):
        self.query_pool = query_pool
        self.running = True
        self.start_time = time.time()
    
    async def run(self):
        """Периодический вывод статистики"""
        logger.info("Монитор статистики запущен")
        
        while self.running:
            await asyncio.sleep(30)  # Каждые 30 секунд
            
            elapsed = time.time() - self.start_time
            stats = self.query_pool.get_stats()
            
            logger.info("=" * 60)
            logger.info(f"СТАТИСТИКА ЗА {elapsed:.0f} СЕКУНД")
            logger.info("=" * 60)
            
            total_queries = 0
            total_errors = 0
            
            for name, data in stats.items():
                total_queries += data['executed']
                total_errors += data['errors']
                avg_time = data['total_time'] / data['executed'] if data['executed'] > 0 else 0
                logger.info(f"  {name:25} : {data['executed']:>8} запросов, ошибок: {data['errors']:>4}, ср.время: {avg_time*1000:.2f} мс")
            
            logger.info("-" * 60)
            logger.info(f"  Всего запросов: {total_queries}, Ошибок: {total_errors}")
            logger.info(f"  QPS: {total_queries / elapsed:.2f} запросов/сек")
            logger.info("=" * 60)
    
    def stop(self):
        self.running = False


# =====================================================
# ОСНОВНАЯ ФУНКЦИЯ
# =====================================================

async def main():
    """Основная асинхронная функция"""
    
    print("=" * 70)
    print("СИМУЛЯТОР АКТИВНОСТИ ПОЛЬЗОВАТЕЛЕЙ")
    print("=" * 70)
    print(f"\nКОНФИГУРАЦИЯ:")
    print(f"  Воркеров (пользователей): {SIMULATOR_CONFIG['num_workers']}")
    print(f"  Макс. запросов/сек: {SIMULATOR_CONFIG['max_queries_per_second']}")
    print(f"  Время работы: {SIMULATOR_CONFIG['run_duration_minutes']} минут" + (" (бесконечно)" if SIMULATOR_CONFIG['run_duration_minutes'] == 0 else ""))
    
    # Загружаем реальные ID абонентов
    print(f"\nЗагрузка реальных ID абонентов из базы данных...")
    real_ids = await load_real_subscriber_ids()
    
    if not real_ids:
        print("❌ Не удалось загрузить ID абонентов! Симулятор остановлен.")
        return
    
    print(f"✅ Загружено {len(real_ids)} реальных ID абонентов")
    print(f"\nНажмите Ctrl+C для остановки...")
    print("=" * 70)
    
    # Создаём пул запросов с реальными ID
    query_pool = create_query_pool(real_ids)
    
    # Создаём ограничитель запросов
    rate_limiter = RateLimiter(SIMULATOR_CONFIG['max_queries_per_second'])
    
    # Запускаем воркеров
    workers = []
    for i in range(SIMULATOR_CONFIG['num_workers']):
        worker = UserWorker(i + 1, query_pool, rate_limiter)
        workers.append(asyncio.create_task(worker.run()))
    
    # Запускаем монитор статистики
    monitor = StatisticsMonitor(query_pool)
    monitor_task = asyncio.create_task(monitor.run())
    
    # Устанавливаем таймаут, если задан
    if SIMULATOR_CONFIG['run_duration_minutes'] > 0:
        await asyncio.sleep(SIMULATOR_CONFIG['run_duration_minutes'] * 60)
        logger.info(f"Время работы истекло ({SIMULATOR_CONFIG['run_duration_minutes']} минут)")
        
        # Останавливаем всех воркеров
        for worker in workers:
            worker.stop()
        
        monitor.stop()
        
        # Ждём завершения
        await asyncio.gather(*workers, monitor_task, return_exceptions=True)
    else:
        # Бесконечная работа до Ctrl+C
        try:
            await asyncio.gather(*workers, monitor_task)
        except KeyboardInterrupt:
            logger.info("\nПолучен сигнал остановки...")
            
            # Останавливаем всех воркеров
            for worker in workers:
                worker.stop()
            
            monitor.stop()
            
            # Ждём завершения
            await asyncio.gather(*workers, monitor_task, return_exceptions=True)
    
    # Финальная статистика
    print("\n" + "=" * 70)
    print("ФИНАЛЬНАЯ СТАТИСТИКА")
    print("=" * 70)
    
    stats = query_pool.get_stats()
    total_queries = 0
    total_errors = 0
    
    for name, data in stats.items():
        total_queries += data['executed']
        total_errors += data['errors']
        avg_time = data['total_time'] / data['executed'] if data['executed'] > 0 else 0
        print(f"  {name:25} : {data['executed']:>8} запросов, ошибок: {data['errors']:>4}, ср.время: {avg_time*1000:.2f} мс")
    
    print("-" * 70)
    print(f"  Всего запросов: {total_queries}")
    print(f"  Всего ошибок: {total_errors}")
    print(f"  Успешность: {(1 - total_errors/total_queries)*100:.2f}%" if total_queries > 0 else "  Нет данных")
    print("=" * 70)
    
    logger.info("Симулятор завершил работу")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Программа прервана пользователем")
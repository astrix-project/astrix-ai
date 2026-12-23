"""
Astrix AI - Enterprise MS SQL Server Management & Real Schema Verification Engine

Provides live connection to SQL Server (SQLEXPRESS / LocalDB), schema inspection,
SET PARSEONLY ON compilation checks, and persistence for users and code history.
"""

import logging
import time
from typing import Optional, Dict, Any, List, Tuple
import pyodbc

logger = logging.getLogger("Astrix.MSSQLManager")

DEFAULT_CONN_STR = (
    "DRIVER={ODBC Driver 18 for SQL Server};"
    "SERVER=.\\SQLEXPRESS;"
    "DATABASE=AstrixDB;"
    "Trusted_Connection=yes;"
    "TrustServerCertificate=yes;"
)


class AstrixMSSQLManager:
    """
    Enterprise MS SQL Server integration manager for Astrix AI.
    """

    def __init__(self, connection_string: str = DEFAULT_CONN_STR):
        self.connection_string = connection_string
        self._is_connected = False

    def get_connection(self):
        """
        Creates and returns a connection to AstrixDB.
        """
        try:
            conn = pyodbc.connect(self.connection_string, timeout=5)
            return conn
        except Exception as e:
            logger.warning(f"Could not connect to SQL Server: {e}")
            return None

    def setup_database(self) -> bool:
        """
        Ensures Database AstrixDB and required tables exist with seeded sample data.
        """
        # Step 1: Ensure database exists
        try:
            master_conn_str = self.connection_string.replace("DATABASE=AstrixDB;", "DATABASE=master;")
            conn = pyodbc.connect(master_conn_str, autocommit=True, timeout=5)
            cursor = conn.cursor()
            cursor.execute("IF NOT EXISTS (SELECT * FROM sys.databases WHERE name = 'AstrixDB') CREATE DATABASE AstrixDB;")
            conn.close()
        except Exception as e:
            logger.error(f"Failed to create AstrixDB database: {e}")
            return False

        # Step 2: Ensure Tables & Seed Data
        try:
            conn = pyodbc.connect(DEFAULT_CONN_STR, autocommit=True, timeout=5)
            cursor = conn.cursor()

            # Table 1: Astrix_Users
            cursor.execute("""
            IF NOT EXISTS (SELECT * FROM sys.tables WHERE name = 'Astrix_Users')
            BEGIN
                CREATE TABLE Astrix_Users (
                    Id INT IDENTITY(1,1) PRIMARY KEY,
                    Name NVARCHAR(100) NOT NULL,
                    Email NVARCHAR(150) NOT NULL UNIQUE,
                    CreatedAt DATETIME DEFAULT GETDATE()
                );
            END
            """)

            # Table 2: Astrix_CodeHistory
            cursor.execute("""
            IF NOT EXISTS (SELECT * FROM sys.tables WHERE name = 'Astrix_CodeHistory')
            BEGIN
                CREATE TABLE Astrix_CodeHistory (
                    Id INT IDENTITY(1,1) PRIMARY KEY,
                    UserEmail NVARCHAR(150) NOT NULL,
                    Prompt NVARCHAR(MAX) NOT NULL,
                    Language NVARCHAR(50) NOT NULL,
                    FileName NVARCHAR(100),
                    FinalCode NVARCHAR(MAX),
                    TotalAttempts INT,
                    DurationMs FLOAT,
                    IsSuccess BIT,
                    CreatedAt DATETIME DEFAULT GETDATE()
                );
            END
            """)

            # Table 3: Musteriler (E-Commerce Sample)
            cursor.execute("""
            IF NOT EXISTS (SELECT * FROM sys.tables WHERE name = 'Musteriler')
            BEGIN
                CREATE TABLE Musteriler (
                    MusteriId INT IDENTITY(1,1) PRIMARY KEY,
                    Ad NVARCHAR(50) NOT NULL,
                    Soyad NVARCHAR(50) NOT NULL,
                    Email NVARCHAR(100) NOT NULL,
                    Sehir NVARCHAR(50),
                    KayitTarihi DATETIME DEFAULT GETDATE()
                );
                INSERT INTO Musteriler (Ad, Soyad, Email, Sehir) VALUES
                (N'Emre', N'Yılmaz', N'emre@astrix.ai', N'İstanbul'),
                (N'Ahmet', N'Kaya', N'ahmet@example.com', N'Ankara'),
                (N'Ayşe', N'Demir', N'ayse@example.com', N'İzmir');
            END
            """)

            # Table 4: Urunler
            cursor.execute("""
            IF NOT EXISTS (SELECT * FROM sys.tables WHERE name = 'Urunler')
            BEGIN
                CREATE TABLE Urunler (
                    UrunId INT IDENTITY(1,1) PRIMARY KEY,
                    UrunAdi NVARCHAR(100) NOT NULL,
                    Kategori NVARCHAR(50),
                    Fiyat DECIMAL(18,2) NOT NULL,
                    StokMiktari INT DEFAULT 0
                );
                INSERT INTO Urunler (UrunAdi, Kategori, Fiyat, StokMiktari) VALUES
                (N'Laptop Pro 16', N'Elektronik', 45000.00, 15),
                (N'Kablosuz Kulaklık', N'Aksesuar', 2500.00, 50),
                (N'Ergonomik Klavye', N'Aksesuar', 1800.00, 30);
            END
            """)

            # Table 5: Siparisler
            cursor.execute("""
            IF NOT EXISTS (SELECT * FROM sys.tables WHERE name = 'Siparisler')
            BEGIN
                CREATE TABLE Siparisler (
                    SiparisId INT IDENTITY(1,1) PRIMARY KEY,
                    MusteriId INT FOREIGN KEY REFERENCES Musteriler(MusteriId),
                    SiparisTarihi DATETIME DEFAULT GETDATE(),
                    ToplamTutar DECIMAL(18,2) NOT NULL,
                    Durum NVARCHAR(50) DEFAULT N'Tamamlandı'
                );
                INSERT INTO Siparisler (MusteriId, ToplamTutar, Durum) VALUES
                (1, 47500.00, N'Tamamlandı'),
                (2, 2500.00, N'Tamamlandı'),
                (1, 1800.00, N'Hazırlanıyor');
            END
            """)

            conn.close()
            self._is_connected = True
            logger.info("AstrixDB schema setup and seed completed successfully!")
            return True
        except Exception as e:
            logger.error(f"Error initializing AstrixDB tables: {e}")
            return False

    def verify_sql_query_live(self, sql_query: str) -> Tuple[bool, Optional[str]]:
        """
        Executes sys.sp_describe_first_result_set against live SQL Server to verify syntax,
        table existence, and column resolution natively without mutating database state!
        """
        try:
            conn = pyodbc.connect(DEFAULT_CONN_STR, timeout=5)
            cursor = conn.cursor()
            
            # Clean single quotes inside SQL query string for sp_describe_first_result_set
            escaped_query = sql_query.replace("'", "''")
            exec_stmt = f"EXEC sys.sp_describe_first_result_set N'{escaped_query}'"
            
            cursor.execute(exec_stmt)
            conn.close()
            return True, None
        except Exception as e:
            error_msg = str(e)
            # Extract clean SQL Server error message if present
            if "[SQL Server]" in error_msg:
                error_msg = error_msg.split("[SQL Server]")[1].split("(")[0].strip()
            logger.warning(f"Live SQL Server verification failed: {error_msg}")
            return False, error_msg

    def save_user(self, name: str, email: str) -> bool:
        try:
            conn = pyodbc.connect(DEFAULT_CONN_STR, autocommit=True, timeout=5)
            cursor = conn.cursor()
            cursor.execute("""
                IF NOT EXISTS (SELECT 1 FROM Astrix_Users WHERE Email = ?)
                INSERT INTO Astrix_Users (Name, Email) VALUES (?, ?)
            """, (email, name, email))
            conn.close()
            return True
        except Exception as e:
            logger.error(f"Failed to save user in SQL Server: {e}")
            return False

    def save_code_history(
        self,
        user_email: str,
        prompt: str,
        language: str,
        file_name: str,
        final_code: str,
        attempts: int,
        duration_ms: float,
        is_success: bool
    ) -> bool:
        try:
            conn = pyodbc.connect(DEFAULT_CONN_STR, autocommit=True, timeout=5)
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO Astrix_CodeHistory 
                (UserEmail, Prompt, Language, FileName, FinalCode, TotalAttempts, DurationMs, IsSuccess)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (user_email, prompt, language, file_name, final_code, attempts, duration_ms, 1 if is_success else 0))
            conn.close()
            return True
        except Exception as e:
            logger.error(f"Failed to save code history in SQL Server: {e}")
            return False

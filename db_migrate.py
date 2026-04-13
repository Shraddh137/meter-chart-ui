import pandas as pd
import os
import getpass
import pyodbc
from datetime import datetime
import textwrap

# --- LangChain + SQLAlchemy ---
from langchain_community.utilities import SQLDatabase
from langchain_community.llms import Ollama
from langchain_core.prompts import PromptTemplate


# --- Helper to clean numeric values ---
def safe_float(val):
    try:
        if pd.isna(val):
            return None
        if isinstance(val, str):
            val = val.strip()
            if val == "" or val.lower() in ["nan", "null", "none", "n/a", "-"]:
                return None
        return float(val)
    except Exception:
        return None


def run():
    EXCEL_FILE = r"C:/Users/AMD/Downloads/meter reading project/BillReport.xlsx"
    FILE_NAME = os.path.basename(EXCEL_FILE)
    LOADED_BY = getpass.getuser()

    # Read Excel file
    df = pd.read_excel(EXCEL_FILE, engine="openpyxl")

    # SQL Server connection
    conn = pyodbc.connect(
        "DRIVER={ODBC Driver 17 for SQL Server};"
        "SERVER=localhost;"
        "DATABASE=meter_project;"
        "UID=DB_USER;"
        "PWD=DB_PASSWORD;"
    )
    cursor = conn.cursor()

    # Create main tables with proper data types if they don't exist
    cursor.execute("""
        IF OBJECT_ID('dbo.CustomerDetails', 'U') IS NULL
        CREATE TABLE dbo.CustomerDetails (
            CustomerUUID UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
            CustomerName NVARCHAR(100),
            CustomerNumber NVARCHAR(50),
            CustomerType NVARCHAR(50),
            CustomerGroup NVARCHAR(50),
            TenancyNo NVARCHAR(50),
            StreetName NVARCHAR(100),
            Brand NVARCHAR(50)
        );
    """)

    cursor.execute("""
        IF OBJECT_ID('dbo.InvoiceDetails', 'U') IS NULL
        CREATE TABLE dbo.InvoiceDetails (
            InvoiceUUID UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
            InvoiceNumber NVARCHAR(50),
            IssueDate DATE,
            CustomerId UNIQUEIDENTIFIER FOREIGN KEY REFERENCES dbo.CustomerDetails(CustomerUUID)
        );
    """)

    cursor.execute("""
        IF OBJECT_ID('dbo.MeterDetails', 'U') IS NULL
        CREATE TABLE dbo.MeterDetails (
            MeterUUID UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
            MeterNumber NVARCHAR(50),
            ElecOnOffMarket DECIMAL(5,2),
            OnMarketNMI DECIMAL(18,2)
        );
    """)

    cursor.execute("""
        IF OBJECT_ID('dbo.ProductDetails', 'U') IS NULL
        CREATE TABLE dbo.ProductDetails (
            ProductUUID UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
            ProductCode NVARCHAR(50),
            PlanDesc NVARCHAR(200)
        );
    """)

    cursor.execute("""
        IF OBJECT_ID('dbo.BillTransactions', 'U') IS NULL
        CREATE TABLE dbo.BillTransactions (
            TransactionUUID UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
            TransDescription NVARCHAR(200),
            StartDate DATE,
            EndDate DATE,
            Units DECIMAL(10,2),
            Multiplier DECIMAL(5,2),
            Usage DECIMAL(10,2),
            UnitRate DECIMAL(10,4),
            ExGSTAmount DECIMAL(10,2),
            InGSTAmount DECIMAL(10,2),
            MeterId UNIQUEIDENTIFIER FOREIGN KEY REFERENCES dbo.MeterDetails(MeterUUID),
            InvoiceId UNIQUEIDENTIFIER FOREIGN KEY REFERENCES dbo.InvoiceDetails(InvoiceUUID),
            ProductId UNIQUEIDENTIFIER FOREIGN KEY REFERENCES dbo.ProductDetails(ProductUUID)
        );
    """)

    # Step A: Check if FileImportHistory exists, create if not
    cursor.execute("""
        IF OBJECT_ID('dbo.FileImportHistory', 'U') IS NULL
        CREATE TABLE dbo.FileImportHistory (
            FileId INT IDENTITY(1,1) PRIMARY KEY,
            FileName NVARCHAR(255) NOT NULL,
            LoadedBy NVARCHAR(100) NOT NULL,
            LoadedAt DATETIME NOT NULL DEFAULT GETDATE()
        );
    """)
    conn.commit()

    # Step B: Check if MigrationLogs exists, create if not
    cursor.execute("""
        IF OBJECT_ID('dbo.MigrationLogs', 'U') IS NULL
        CREATE TABLE dbo.MigrationLogs (
            LogId INT IDENTITY(1,1) PRIMARY KEY,
            TableName NVARCHAR(255),
            RecordId NVARCHAR(255),
            Operation NVARCHAR(100),
            Status NVARCHAR(50),
            ErrorMessage NVARCHAR(MAX),
            LoggedAt DATETIME DEFAULT GETDATE()
        );
    """)
    conn.commit()

    # Step C: Check if file already processed
    cursor.execute("SELECT COUNT(*) FROM dbo.FileImportHistory WHERE FileName = ?", FILE_NAME)
    if cursor.fetchone()[0] > 0:
        print(f"[INFO] File '{FILE_NAME}' already loaded. Skipping migration.")
        cursor.close()
        conn.close()
        return

    # Helper for logging
    def log_migration(table, record_id, operation, status, error=None):
        cursor.execute("""
            INSERT INTO dbo.MigrationLogs
            (TableName, RecordId, Operation, Status, ErrorMessage, LoggedAt)
            VALUES (?, ?, ?, ?, ?, ?)
        """, table, record_id, operation, status, error, datetime.now())
        conn.commit()

    # Iterate over Excel rows
    for index, row in df.iterrows():
        try:
            invoice_number = row.get("Invoice Number")
            customer_number = row.get("Customer Number")
            issue_date = row.get("Issue date")
            customer_name = row.get("Customer Name")
            customer_type = row.get("Customer Type")
            tenancy_num = row.get("Tenancy No.")
            street_name = row.get("Street Name")
            group_value = row.get("Group")
            brand = row.get("Brand")

            meter_number = row.get("Meter Number")
            on_mkt_nmi = safe_float(row.get("On Market NMI"))
            elec_on_off = safe_float(row.get("ELEC ON/OFF Market"))
            product_code = row.get("PRODUCT")
            plan_desc = row.get("Plan Desc")

            # Step 1: Customer
            cursor.execute("SELECT CustomerUUID FROM dbo.CustomerDetails WHERE CustomerNumber = ?", customer_number)
            cust_row = cursor.fetchone()
            if cust_row is None:
                cursor.execute("""
                    INSERT INTO dbo.CustomerDetails
                    (CustomerNumber, CustomerName, CustomerType, Brand, TenancyNo, StreetName, CustomerGroup)
                    OUTPUT INSERTED.CustomerUUID
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, customer_number, customer_name, customer_type, brand, tenancy_num, street_name, group_value)
                customer_id = cursor.fetchone()[0]
                log_migration("CustomerDetails", customer_number, "INSERT_CUSTOMER", "SUCCESS",
                              f"Inserted new customer {customer_number} with UUID {customer_id}")
            else:
                customer_id = cust_row[0]

            # Step 2: Invoice
            cursor.execute("SELECT InvoiceUUID FROM dbo.InvoiceDetails WHERE InvoiceNumber = ?", invoice_number)
            inv_row = cursor.fetchone()
            if inv_row is None:
                cursor.execute("""
                    INSERT INTO dbo.InvoiceDetails (InvoiceNumber, IssueDate, CustomerId)
                    OUTPUT INSERTED.InvoiceUUID
                    VALUES (?, ?, ?)
                """, invoice_number, issue_date, customer_id)
                invoice_id = cursor.fetchone()[0]
                log_migration("InvoiceDetails", invoice_number, "INSERT_INVOICE", "SUCCESS",
                              f"Inserted new invoice {invoice_number} with UUID {invoice_id}")
            else:
                invoice_id = inv_row[0]

            # Step 3: Meter
            cursor.execute("SELECT MeterUUID FROM dbo.MeterDetails WHERE MeterNumber = ?", meter_number)
            meter_row = cursor.fetchone()
            if meter_row is None:
                cursor.execute("""
                    INSERT INTO dbo.MeterDetails (MeterNumber, OnMarketNMI, ElecOnOffMarket)
                    OUTPUT INSERTED.MeterUUID
                    VALUES (?, ?, ?)
                """, meter_number, on_mkt_nmi, elec_on_off)
                meter_id = cursor.fetchone()[0]
                log_migration("MeterDetails", meter_number, "INSERT_METER", "SUCCESS",
                              f"Inserted new meter {meter_number} with UUID {meter_id}")
            else:
                meter_id = meter_row[0]

            # Step 4: Product
            cursor.execute("SELECT ProductUUID FROM dbo.ProductDetails WHERE ProductCode = ?", product_code)
            prod_row = cursor.fetchone()
            if prod_row is None:
                cursor.execute("""
                    INSERT INTO dbo.ProductDetails (ProductCode, PlanDesc)
                    OUTPUT INSERTED.ProductUUID
                    VALUES (?, ?)
                """, product_code, plan_desc)
                product_id = cursor.fetchone()[0]
                log_migration("ProductDetails", product_code, "INSERT_PRODUCT", "SUCCESS",
                              f"Inserted new product {product_code} with UUID {product_id}")
            else:
                product_id = prod_row[0]

            # Step 5: BillTransactions
            cursor.execute("""
                INSERT INTO dbo.BillTransactions
                ([InvoiceId], [MeterId], [ProductId], [TransDescription],
                 [StartDate], [EndDate], [Units], [Multiplier], [Usage], [UnitRate],
                 [ExGSTAmount], [InGSTAmount])
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            invoice_id, meter_id, product_id,
            row.get("trans_description"), row.get("start_date"), row.get("end_date"),
            safe_float(row.get("Units")), safe_float(row.get("multiplier")),
            safe_float(row.get("Usage")), safe_float(row.get("unit_rate")),
            safe_float(row.get("ex-GST Amount")), safe_float(row.get("inc-GST Amount")))
            log_migration("BillTransactions", invoice_number, "INSERT_BILLTRANSACTION", "SUCCESS",
                          f"Inserted bill transaction for invoice {invoice_number}")

        except Exception as e:
            log_migration("ROW_PROCESS", str(invoice_number), "FAILED", "FAILED", str(e))
            print(f"[ERROR] Row {index+1} failed: {e}")

    # Mark file as loaded
    cursor.execute("INSERT INTO dbo.FileImportHistory (FileName, LoadedBy) VALUES (?, ?)", (FILE_NAME, LOADED_BY))
    conn.commit()

    cursor.close()
    conn.close()
    print(f"✅ Migration completed successfully for file: {FILE_NAME}")


def migrate_database():
    """Helper for FastAPI route compatibility."""
    run()


# ------------------- OLLAMA + LangChain Section -------------------

# Database schema definition
DB_SCHEMA = """
Table: [MeterDetails]
  - MeterNumber: NVARCHAR(50) - Unique identifier for the meter
  - ElecOnOffMarket: DECIMAL(5,2) - Numeric indicator for on/off market
  - OnMarketNMI: DECIMAL(18,2) - National Metering Identifier as numeric
  - MeterUUID: UNIQUEIDENTIFIER - Primary key UUID for the meter

Table: [InvoiceDetails]
  - InvoiceNumber: NVARCHAR(50) - Invoice number
  - IssueDate: DATE - Date the invoice was issued
  - InvoiceUUID: UNIQUEIDENTIFIER (PK) - Primary key UUID for the invoice
  - CustomerId: UNIQUEIDENTIFIER (FK) - Foreign key to CustomerDetails.CustomerUUID

Table: [CustomerDetails]
  - CustomerUUID: UNIQUEIDENTIFIER (PK) - Primary key UUID for the customer
  - CustomerName: NVARCHAR(100) - Name of the customer
  - CustomerNumber: NVARCHAR(50) - Customer account number
  - CustomerType: NVARCHAR(50) - Type of customer
  - CustomerGroup: NVARCHAR(50) - Customer group classification
  - TenancyNo: NVARCHAR(50) - Tenancy number
  - StreetName: NVARCHAR(100) - Street name of the address
  - Brand: NVARCHAR(50) - Brand associated with the customer
  
Table: [BillTransactions]
  - TransactionUUID: UNIQUEIDENTIFIER (PK) - Primary key UUID for the transaction
  - TransDescription: NVARCHAR(200) - Description of the transaction
  - StartDate: DATE - Start date of the billing period
  - EndDate: DATE - End date of the billing period
  - Units: DECIMAL(10,2) - Number of units consumed
  - Multiplier: DECIMAL(5,2) - Multiplier factor
  - Usage: DECIMAL(10,2) - Calculated usage
  - UnitRate: DECIMAL(10,4) - Rate per unit
  - ExGSTAmount: DECIMAL(10,2) - Amount excluding GST
  - InGSTAmount: DECIMAL(10,2) - Amount including GST
  - MeterId: UNIQUEIDENTIFIER (FK) - Foreign key to meter
  - InvoiceId: UNIQUEIDENTIFIER (FK) - Foreign key to invoice
  - ProductId: UNIQUEIDENTIFIER (FK) - Foreign key to product

Table: [ProductDetails]
  - ProductUUID: UNIQUEIDENTIFIER (PK) - Primary key UUID for the product
  - ProductCode: NVARCHAR(50) - Product code
  - PlanDesc: NVARCHAR(200) - Plan description
"""

def query_with_ollama(question: str) -> dict:
    """
    Execute a natural language query using Ollama LLM.
    Returns a dictionary with query results or error information.
    Designed for API use (non-interactive).
    """
    try:
        llm = Ollama(model="mistral:7b")

        # Updated prompt with correct column names
        prompt_template = PromptTemplate(
            input_variables=["question", "schema"],
            template=textwrap.dedent("""
                You are an expert SQL Server query generator.
                Given the schema and user's question, write a correct SQL Server query.

                ❗ Rules:
                - Do not use parentheses after DESC in ORDER BY.
                - Always wrap table/column names with [ ].
                - Use CAST(GETDATE() AS date) for today's date.
                - Output only the SQL query.

                Schema:
                {schema}

                Question:
                {question}
            """)
        )

        conn = pyodbc.connect(
            "DRIVER={ODBC Driver 17 for SQL Server};"
            "SERVER=localhost;"
            "DATABASE=meter_project;"
            "UID=DB_USER;"
            "PWD=DB_PASSWORD;"
        )
        cursor = conn.cursor()

        # Generate SQL query
        sql_query = llm.invoke(prompt_template.format(question=question, schema=DB_SCHEMA))
        
        try:
            cursor.execute(sql_query)
            columns = [col[0] for col in cursor.description] if cursor.description else []
            rows = cursor.fetchall()
            
            # Convert to list of dictionaries for JSON serialization
            results = []
            for row in rows:
                row_dict = {}
                for i, col in enumerate(columns):
                    value = row[i]
                    # Handle datetime objects
                    if isinstance(value, datetime):
                        value = value.isoformat()
                    row_dict[col] = value
                results.append(row_dict)
            
            cursor.close()
            conn.close()
            
            return {
                "success": True,
                "query": sql_query,
                "data": results,
                "row_count": len(results)
            }
            
        except Exception as e:
            # Try to fix the query
            fix_prompt = f"""
            The following SQL query failed in SQL Server:

            {sql_query}

            Error: {str(e)}

            Based on this schema:
            {DB_SCHEMA}

            Question: {question}

            Correct the SQL and output only the fixed query.
            """
            fixed_query = llm.invoke(fix_prompt)
            
            try:
                cursor.execute(fixed_query)
                columns = [col[0] for col in cursor.description] if cursor.description else []
                rows = cursor.fetchall()
                
                # Convert to list of dictionaries
                results = []
                for row in rows:
                    row_dict = {}
                    for i, col in enumerate(columns):
                        value = row[i]
                        if isinstance(value, datetime):
                            value = value.isoformat()
                        row_dict[col] = value
                    results.append(row_dict)
                
                cursor.close()
                conn.close()
                
                return {
                    "success": True,
                    "query": fixed_query,
                    "original_query": sql_query,
                    "was_fixed": True,
                    "data": results,
                    "row_count": len(results)
                }
                
            except Exception as e2:
                cursor.close()
                conn.close()
                return {
                    "success": False,
                    "error": str(e2),
                    "original_error": str(e),
                    "query": sql_query,
                    "fixed_query": fixed_query
                }
    
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": "Failed to initialize LLM or database connection"
        }


def ask_with_ollama():
    connection_string = (
        "mssql+pyodbc://DB_USER:DB_PASSWORD@localhost/meter_project"
        "?driver=ODBC+Driver+17+for+SQL+Server"
    )
    db = SQLDatabase.from_uri(connection_string)
    llm = Ollama(model="mistral:7b")

    # Updated prompt with correct column names
    prompt_template = PromptTemplate(
        input_variables=["question", "schema"],
        template=textwrap.dedent("""
            You are an expert SQL Server query generator.
            Given the schema and user's question, write a correct SQL Server query.

            ❗ Rules:
            - Do not use parentheses after DESC in ORDER BY.
            - Always wrap table/column names with [ ].
            - Use CAST(GETDATE() AS date) for today’s date.
            - Output only the SQL query.

            Schema:
            {schema}

            Question:
            {question}
        """)
    )

    schema = """
    Table: [MeterDetails]
      - MeterNumber: NVARCHAR(50) - Unique identifier for the meter
      - ElecOnOffMarket: DECIMAL(5,2) - Numeric indicator for on/off market
      - OnMarketNMI: DECIMAL(18,2) - National Metering Identifier as numeric
      - MeterUUID: UNIQUEIDENTIFIER - Primary key UUID for the meter

    Table: [InvoiceDetails]
      - InvoiceNumber: NVARCHAR(50) - Invoice number
      - IssueDate: DATE - Date the invoice was issued
      - InvoiceUUID: UNIQUEIDENTIFIER (PK) - Primary key UUID for the invoice
      - CustomerId: UNIQUEIDENTIFIER (FK) - Foreign key to CustomerDetails.CustomerUUID

    Table: [CustomerDetails]
      - CustomerUUID: UNIQUEIDENTIFIER (PK) - Primary key UUID for the customer
      - CustomerName: NVARCHAR(100) - Name of the customer
      - CustomerNumber: NVARCHAR(50) - Customer account number
      - CustomerType: NVARCHAR(50) - Type of customer
      - CustomerGroup: NVARCHAR(50) - Customer group classification
      - TenancyNo: NVARCHAR(50) - Tenancy number
      - StreetName: NVARCHAR(100) - Street name of the address
      - Brand: NVARCHAR(50) - Brand associated with the customer
      
    Table: [BillTransactions]
      - TransactionUUID: UNIQUEIDENTIFIER (PK) - Primary key UUID for the transaction
      - TransDescription: NVARCHAR(200) - Description of the transaction
      - StartDate: DATE - Start date of the billing period
      - EndDate: DATE - End date of the billing period
      - Units: DECIMAL(10,2) - Number of units consumed
      - Multiplier: DECIMAL(5,2) - Multiplier factor
      - Usage: DECIMAL(10,2) - Calculated usage
      - UnitRate: DECIMAL(10,4) - Rate per unit
      - ExGSTAmount: DECIMAL(10,2) - Amount excluding GST
      - InGSTAmount: DECIMAL(10,2) - Amount including GST
      - MeterId: UNIQUEIDENTIFIER (FK) - Foreign key to meter
      - InvoiceId: UNIQUEIDENTIFIER (FK) - Foreign key to invoice
      - ProductId: UNIQUEIDENTIFIER (FK) - Foreign key to product

    Table: [ProductDetails]
      - ProductUUID: UNIQUEIDENTIFIER (PK) - Primary key UUID for the product
      - ProductCode: NVARCHAR(50) - Product code
      - PlanDesc: NVARCHAR(200) - Plan description
    """

    conn = pyodbc.connect(
        "DRIVER={ODBC Driver 17 for SQL Server};"
        "SERVER=localhost;"
        "DATABASE=meter_project;"
        "UID=DB_USER;"
        "PWD=DB_PASSWORD;"
    )
    cursor = conn.cursor()

    while True:
        question = input("\n💬 Ask your question (or type 'exit'): ")
        if question.lower() == "exit":
            break

        sql_query = llm.invoke(prompt_template.format(question=question, schema=schema))
        print("\n🧠 Generated SQL:\n", sql_query)

        try:
            cursor.execute(sql_query)
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()
            df = pd.DataFrame.from_records(rows, columns=columns)
            print("\n📊 Result:\n", df)
        except Exception as e:
            print("\n⚠️ SQL Error:", e)
            print("🔧 Asking Ollama to fix query...")
            fix_prompt = f"""
            The following SQL query failed in SQL Server:

            {sql_query}

            Error: {str(e)}

            Based on this schema:
            {schema}

            Question: {question}

            Correct the SQL and output only the fixed query.
            """
            fixed_query = llm.invoke(fix_prompt)
            print("\n🛠️ Fixed Query:\n", fixed_query)
            try:
                cursor.execute(fixed_query)
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()
                df = pd.DataFrame.from_records(rows, columns=columns)
                print("\n✅ Fixed Result:\n", df)
            except Exception as e2:
                print("\n❌ Still error after fix:", e2)

    cursor.close()
    conn.close()


def migrate_database():
    run()


if __name__ == "__main__":
    migrate_database()

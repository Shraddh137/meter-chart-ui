import pyodbc
from datetime import datetime
import textwrap
from langchain_community.llms import Ollama
from langchain_core.prompts import PromptTemplate


llm = Ollama(model="mistral:7b")


# Database schema definition
DB_SCHEMA = """
Table: [MeterDetails]
  - MeterUUID: UNIQUEIDENTIFIER (PK) - Primary key UUID for the meter
  - MeterNumber: NVARCHAR(50) - Unique identifier for the meter
  - ElecOnOffMarket: DECIMAL(5,2) - Numeric indicator for on/off market
  - OnMarketNMI: DECIMAL(18,2) - National Metering Identifier as numeric

Table: [InvoiceDetails]
  - InvoiceUUID: UNIQUEIDENTIFIER (PK) - Primary key UUID for the invoice
  - InvoiceNumber: NVARCHAR(50) - Invoice number
  - IssueDate: DATE (YYYY-MM-DD format) - Date the invoice was issued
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
  - StartDate: DATE (YYYY-MM-DD format) - Start date of the billing period
  - EndDate: DATE (YYYY-MM-DD format) - End date of the billing period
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
        # llm = Ollama(model="mistral:7b")

        # Updated prompt with correct column names
        prompt_template = PromptTemplate(
            input_variables=["question", "schema"],
            template=textwrap.dedent("""
                You are an expert SQL Server query generator for Microsoft SQL Server.
                Given the schema and user's question, write a correct SQL Server query.

                CRITICAL: Output ONLY the raw SQL query as plain text. Do not include ANY explanations, comments, code blocks, backticks (`), markdown, or additional text. The response must be executable SQL only, using SQL Server syntax.

                ❗ Rules:
                - This is Microsoft SQL Server, not MySQL or PostgreSQL. Use [ ] to wrap table and column names, not backticks (`) or double quotes.
                - Do not use parentheses after DESC in ORDER BY.
                - Use CAST(GETDATE() AS date) for today's date.
                - Always use schema as dbo, e.g. dbo.MeterDetails, dbo.InvoiceDetails, etc.
                - When calculating amounts or totals, use InGSTAmount (which includes GST) instead of ExGSTAmount.
                - Use appropriate CAST or CONVERT functions when comparing or calculating with numeric/date fields.
                - All DATE fields are in YYYY-MM-DD format. When comparing dates, use format 'YYYY-MM-DD' (e.g., '2025-12-31').

                📊 TABLE RELATIONSHIPS (Keys for proper joins):
                - [InvoiceDetails].[InvoiceUUID] ←→ [BillTransactions].[InvoiceId]
                - [MeterDetails].[MeterUUID] ←→ [BillTransactions].[MeterId]
                - [ProductDetails].[ProductUUID] ←→ [BillTransactions].[ProductId]
                - [CustomerDetails].[CustomerUUID] ←→ [InvoiceDetails].[CustomerId]

                🔗 COMMON JOIN PATTERNS:
                Pattern A - Get customer with invoices and billing:
                  SELECT ... FROM dbo.[BillTransactions] bt
                  INNER JOIN dbo.[InvoiceDetails] i ON bt.[InvoiceId] = i.[InvoiceUUID]
                  INNER JOIN dbo.[CustomerDetails] c ON i.[CustomerId] = c.[CustomerUUID]
                  INNER JOIN dbo.[MeterDetails] m ON bt.[MeterId] = m.[MeterUUID]
                  INNER JOIN dbo.[ProductDetails] p ON bt.[ProductId] = p.[ProductUUID]

                Pattern B - Aggregate by customer:
                  SELECT c.[CustomerName], SUM(bt.[InGSTAmount]) as TotalAmount
                  FROM dbo.[BillTransactions] bt
                  INNER JOIN dbo.[InvoiceDetails] i ON bt.[InvoiceId] = i.[InvoiceUUID]
                  INNER JOIN dbo.[CustomerDetails] c ON i.[CustomerId] = c.[CustomerUUID]
                  GROUP BY c.[CustomerUUID], c.[CustomerName]

                Schema:
                {schema}

                Question:
                {question}
            """)
        )
        sql_query = llm.invoke(prompt_template.format(question=question, schema=DB_SCHEMA))
        # Clean the response to remove any unwanted formatting
        import re
        sql_query = sql_query.strip().lstrip('```sql').rstrip('```').strip()
        # Replace backticks with square brackets for SQL Server
        sql_query = re.sub(r'`([^`]+)`', r'[\1]', sql_query)
        conn = pyodbc.connect(
            "DRIVER={ODBC Driver 17 for SQL Server};"
            "SERVER=localhost;"
            "DATABASE=meter_project;"
            "UID=DB_USER;"
            "PWD=DB_PASSWORD;"
        )
        cursor = conn.cursor()
        print(cursor)
        # Generate SQL query
        
        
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
            
            response = {
                "success": True,
                "query": sql_query,
                "data": results,
                "row_count": len(results)
            }
            if len(results) == 0:
                response["message"] = "No records found for the query."
            
            return response
            
        except Exception as e:
            # Try to fix the query
            fix_prompt = f"""
            The following SQL query failed in SQL Server:

            {sql_query}

            Error: {str(e)}

            Refer to these KEY RELATIONSHIPS for proper joins:
            - [InvoiceDetails].[InvoiceUUID] ←→ [BillTransactions].[InvoiceId]
            - [MeterDetails].[MeterUUID] ←→ [BillTransactions].[MeterId]
            - [ProductDetails].[ProductUUID] ←→ [BillTransactions].[ProductId]
            - [CustomerDetails].[CustomerUUID] ←→ [InvoiceDetails].[CustomerId]

            Remember: All DATE fields use YYYY-MM-DD format when comparing or filtering (e.g., '2025-12-31').

            Based on this schema:
            {DB_SCHEMA}

            Question: {question}

            CRITICAL: Output ONLY the corrected raw SQL query as plain text. Do not include ANY explanations, comments, code blocks, backticks (`), markdown, or additional text. The response must be executable SQL only, using SQL Server syntax with [ ] for identifiers.
            """
            fixed_query = llm.invoke(fix_prompt)
            # Clean the response
            fixed_query = fixed_query.strip().lstrip('```sql').rstrip('```').strip()
            fixed_query = re.sub(r'`([^`]+)`', r'[\1]', fixed_query)
            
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
                
                response = {
                    "success": True,
                    "query": fixed_query,
                    "original_query": sql_query,
                    "was_fixed": True,
                    "data": results,
                    "row_count": len(results)
                }
                if len(results) == 0:
                    response["message"] = "No records found for the corrected query."
                
                return response
                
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

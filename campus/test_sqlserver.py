import pyodbc

try:
    # Try different connection strings
    connection_strings = [
        'DRIVER={ODBC Driver 17 for SQL Server};SERVER=localhost;DATABASE=placement_db;Trusted_Connection=yes;',
        'DRIVER={ODBC Driver 17 for SQL Server};SERVER=.;DATABASE=placement_db;Trusted_Connection=yes;',
        'DRIVER={ODBC Driver 17 for SQL Server};SERVER=(local);DATABASE=placement_db;Trusted_Connection=yes;',
        'DRIVER={ODBC Driver 17 for SQL Server};SERVER=localhost\\SQLEXPRESS;DATABASE=placement_db;Trusted_Connection=yes;',
    ]
    
    for conn_str in connection_strings:
        print(f"Trying: {conn_str}")
        try:
            conn = pyodbc.connect(conn_str)
            print("✅ SUCCESS! Connected to SQL Server")
            conn.close()
            break
        except Exception as e:
            print(f"❌ Failed: {e}")
            print("-" * 50)
            
except Exception as e:
    print(f"Error: {e}")
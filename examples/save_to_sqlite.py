"""Store sensor readings (as a pandas DataFrame) in a local SQLite database.

A small helper intended as a first, local way of storing and organising
FloraStream data before it goes anywhere else. Run it directly to see a demo
that writes a few sample rows to ``example.db``.
"""

import sqlite3

import pandas as pd


def save_dataframe_to_sqlite(df, db_file, table_name, mode='append'):
    """
    Save a pandas DataFrame to a SQLite database.

    Parameters:
        df (pd.DataFrame): The DataFrame to save.
        db_file (str): Path to the SQLite database file. SQLite creates the file if it doesn't exist.
        table_name (str): Name of the table to write the data.
        mode (str): 'new' to create a new table (overwrites if exists), 'append' to add to an existing table.
                    Default is 'append'.

    Raises:
        ValueError: If mode is not 'new' or 'append'.
    """
    # Set if_exists parameter based on mode: 'replace' for new (creates new table) or 'append'
    if mode == 'new':
        if_exists_option = 'replace'
    elif mode == 'append':
        if_exists_option = 'append'
    else:
        raise ValueError("mode must be either 'new' or 'append'")

    # Connect to the SQLite database (creates db_file if it doesn't exist)
    conn = sqlite3.connect(db_file)

    try:
        # Write the DataFrame to the SQLite database
        df.to_sql(table_name, conn, if_exists=if_exists_option, index=False)
        print(f"Data saved to table '{table_name}' in database '{db_file}' using mode '{mode}'.")
    except Exception as e:
        print("An error occurred:", e)
    finally:
        # Always close the connection
        conn.close()


# Example usage (sample values, shaped like the readings the Pico W sends):
if __name__ == '__main__':
    # Create a sample DataFrame
    data = {
        'timestamp': ['2025-03-16 12:00:00'] * 3,
        'sensor': ['SoilH1', 'SoilH2', 'Light1'],
        'units': ['%', '%', '%'],
        'converted_stats_mean': [72.4, 68.2, 41.0],
    }
    df = pd.DataFrame(data)

    # Save the DataFrame to a new table (will replace if table already exists)
    save_dataframe_to_sqlite(df, 'example.db', 'readings', mode='new')

    # Create another DataFrame to append data
    data_append = {
        'timestamp': ['2025-03-16 12:05:00'] * 2,
        'sensor': ['SoilH1', 'SoilH2'],
        'units': ['%', '%'],
        'converted_stats_mean': [72.1, 68.0],
    }
    df_append = pd.DataFrame(data_append)

    # Append the new data to the existing table
    save_dataframe_to_sqlite(df_append, 'example.db', 'readings', mode='append')
